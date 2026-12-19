import os
import uuid
import hashlib
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.db.models import Document, DocumentChunk
from app.core.config import settings
from app.parsers import get_parser_for_file, TextChunker
from app.schemas.document import (
    DocumentResponse, 
    DocumentDetailResponse, 
    DocumentChunkResponse, 
    DocumentUploadResponse
)

router = APIRouter(prefix="/documents", tags=["Documents"])

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_documents(
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload one or multiple documents, parse text preserving page numbers,
    chunk them and store chunks into SQLite.
    """
    if not files:
        raise HTTPException(status_code=400, detail="未提供任何檔案。")

    uploaded_docs: List[Document] = []
    chunker = TextChunker(chunk_size=600, chunk_overlap=100)

    for file in files:
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400, 
                detail=f"不支援的檔案格式: {file.filename}。僅支援 PDF, DOCX, TXT。"
            )

        # Read file bytes & compute SHA256
        content = await file.read()
        file_size = len(content)
        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400, 
                detail=f"檔案大小超過 50MB 限制: {file.filename}"
            )

        file_hash = hashlib.sha256(content).hexdigest()

        # Check if already uploaded and completed
        existing_doc_res = await db.execute(
            select(Document).where(Document.file_hash == file_hash)
        )
        existing_doc = existing_doc_res.scalar_one_or_none()
        if existing_doc:
            # File already exists
            uploaded_docs.append(existing_doc)
            continue

        # Save to local storage with UUID prefix to prevent collisions
        safe_filename = f"{uuid.uuid4().hex[:8]}_{file.filename}"
        storage_path = os.path.join(str(settings.UPLOAD_DIR), safe_filename)

        with open(storage_path, "wb") as f:
            f.write(content)

        # Create Document record
        doc = Document(
            filename=file.filename,
            file_type=ext.replace(".", ""),
            file_size=file_size,
            file_hash=file_hash,
            storage_path=storage_path,
            parse_status="PARSING"
        )
        db.add(doc)
        await db.flush()  # obtain doc.id

        try:
            # Parse document
            parser = get_parser_for_file(file.filename)
            parsed_doc = parser.parse(storage_path)

            # Chunk document
            chunks_data = chunker.chunk_document(parsed_doc)

            # Insert chunks into database
            for c in chunks_data:
                db_chunk = DocumentChunk(
                    document_id=doc.id,
                    chunk_index=c.chunk_index,
                    page_number=c.page_number,
                    start_char=c.start_char,
                    end_char=c.end_char,
                    content=c.content
                )
                db.add(db_chunk)

            doc.parse_status = "COMPLETED"
            doc.error_message = None
            await db.flush()

            # Best-effort embedding generation for new chunks
            try:
                from app.llm.embeddings import GeminiEmbeddingService
                await GeminiEmbeddingService().ensure_chunks_embedded(db, [doc.id])
            except Exception as emb_err:
                print(f"[Upload Embedding] Deferred embedding for {file.filename}: {emb_err}")
        except Exception as e:
            doc.parse_status = "FAILED"
            doc.error_message = str(e)

        await db.commit()
        await db.refresh(doc)
        uploaded_docs.append(doc)

    # Convert to response objects with chunk count
    response_list = []
    for d in uploaded_docs:
        count_res = await db.execute(
            select(func.count(DocumentChunk.id)).where(DocumentChunk.document_id == d.id)
        )
        chunk_count = count_res.scalar() or 0
        response_list.append(DocumentResponse(
            id=d.id,
            filename=d.filename,
            file_type=d.file_type,
            file_size=d.file_size,
            file_hash=d.file_hash,
            parse_status=d.parse_status,
            error_message=d.error_message,
            chunk_count=chunk_count,
            created_at=d.created_at,
            updated_at=d.updated_at
        ))

    return DocumentUploadResponse(
        message=f"成功處理 {len(response_list)} 份檔案。",
        documents=response_list
    )


@router.get("", response_model=List[DocumentResponse])
async def list_documents(
    query: Optional[str] = Query(None, description="Search by filename"),
    db: AsyncSession = Depends(get_db)
):
    """List all documents with chunk counts."""
    stmt = select(Document)
    if query:
        stmt = stmt.where(Document.filename.ilike(f"%{query}%"))
    stmt = stmt.order_by(Document.created_at.desc())

    result = await db.execute(stmt)
    docs = result.scalars().all()

    response = []
    for d in docs:
        count_res = await db.execute(
            select(func.count(DocumentChunk.id)).where(DocumentChunk.document_id == d.id)
        )
        chunk_count = count_res.scalar() or 0
        response.append(DocumentResponse(
            id=d.id,
            filename=d.filename,
            file_type=d.file_type,
            file_size=d.file_size,
            file_hash=d.file_hash,
            parse_status=d.parse_status,
            error_message=d.error_message,
            chunk_count=chunk_count,
            created_at=d.created_at,
            updated_at=d.updated_at
        ))

    return response


@router.get("/{document_id}", response_model=DocumentDetailResponse)
async def get_document(
    document_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get single document details with preview chunks."""
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.chunks))
        .where(Document.id == document_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="找不到指定文件。")

    # Order chunks by chunk_index
    chunks = sorted(doc.chunks, key=lambda c: c.chunk_index)
    preview_parts = [c.content for c in chunks[:5]]
    preview_text = "\n\n---\n\n".join(preview_parts)

    return DocumentDetailResponse(
        id=doc.id,
        filename=doc.filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        file_hash=doc.file_hash,
        parse_status=doc.parse_status,
        error_message=doc.error_message,
        chunk_count=len(chunks),
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        chunks=[DocumentChunkResponse.model_validate(c) for c in chunks],
        preview_text=preview_text
    )


@router.get("/{document_id}/chunks", response_model=List[DocumentChunkResponse])
async def get_document_chunks(
    document_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get all chunks for a document."""
    result = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
    )
    chunks = result.scalars().all()
    return [DocumentChunkResponse.model_validate(c) for c in chunks]


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Delete a document, its chunks, and the local file on disk."""
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="找不到指定文件。")

    # Delete local file if it exists
    if doc.storage_path and os.path.exists(doc.storage_path):
        try:
            os.remove(doc.storage_path)
        except OSError:
            pass

    # Delete DB records
    from app.db.models import Citation, TaskDocumentRef
    await db.execute(delete(Citation).where(Citation.document_id == document_id))
    await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
    await db.execute(delete(TaskDocumentRef).where(TaskDocumentRef.document_id == document_id))
    await db.delete(doc)
    await db.commit()

    return {"message": f"文件「{doc.filename}」已成功刪除。"}


@router.post("/sync")
async def trigger_storage_sync():
    """
    Directly scans backend/storage/uploads/ and synchronizes physical files with SQLite.
    Automatically parses unindexed files and clears deleted ones.
    """
    from app.db.sync import sync_storage_folder
    result = await sync_storage_folder()
    return {
        "message": "硬碟目錄掃描與資料庫同步完成",
        **result
    }
