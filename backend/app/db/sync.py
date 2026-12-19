import os
import re
import hashlib
from typing import List, Dict, Any
from sqlalchemy import select, delete
from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.db.models import Document, DocumentChunk, Citation, TaskDocumentRef
from app.parsers import get_parser_for_file, TextChunker

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md"}

def clean_display_filename(filename: str) -> str:
    """
    Remove UUID prefix like '2b4c3da2_' from storage filename
    to restore the original clean filename.
    """
    match = re.match(r"^[0-9a-fA-F]{8}_(.*)$", filename)
    if match:
        return match.group(1)
    return filename

async def sync_storage_folder() -> Dict[str, Any]:
    """
    Scan backend/storage/uploads/ directory, synchronize physical files
    with SQLite documents and document_chunks.
    - If file exists on disk but not in DB -> Parse, chunk, and index into DB.
    - If DB record exists but file deleted from disk -> Remove orphaned DB record.
    """
    upload_dir = str(settings.UPLOAD_DIR)
    if not os.path.exists(upload_dir):
        os.makedirs(upload_dir, exist_ok=True)
        return {"synced": 0, "removed": 0, "total": 0}

    chunker = TextChunker(chunk_size=600, chunk_overlap=100)
    synced_count = 0
    removed_count = 0

    async with AsyncSessionLocal() as session:
        # 1. Get all current DB documents
        db_docs_res = await session.execute(select(Document))
        db_docs = db_docs_res.scalars().all()
        db_by_hash = {d.file_hash: d for d in db_docs}
        db_by_path = {os.path.normpath(d.storage_path): d for d in db_docs if d.storage_path}

        # 2. Scan physical files in upload directory
        disk_files = []
        for fname in os.listdir(upload_dir):
            if fname.startswith("."):
                continue  # skip .gitkeep or hidden files
            ext = os.path.splitext(fname)[1].lower()
            if ext in SUPPORTED_EXTENSIONS:
                fpath = os.path.normpath(os.path.join(upload_dir, fname))
                disk_files.append((fname, ext, fpath))

        # Check for newly discovered files
        for fname, ext, fpath in disk_files:
            try:
                with open(fpath, "rb") as f:
                    content = f.read()
                file_hash = hashlib.sha256(content).hexdigest()
                file_size = len(content)

                # If already indexed by hash, verify storage_path
                if file_hash in db_by_hash:
                    doc = db_by_hash[file_hash]
                    if os.path.normpath(doc.storage_path) != fpath:
                        doc.storage_path = fpath
                        await session.commit()
                    continue

                display_name = clean_display_filename(fname)
                print(f"[Storage Sync] Discovering unindexed file: {display_name} ({fpath})")

                # Create document record
                doc = Document(
                    filename=display_name,
                    file_type=ext.replace(".", ""),
                    file_size=file_size,
                    file_hash=file_hash,
                    storage_path=fpath,
                    parse_status="PARSING"
                )
                session.add(doc)
                await session.flush()

                # Parse and chunk
                parser = get_parser_for_file(fname)
                parsed_doc = parser.parse(fpath)
                chunks_data = chunker.chunk_document(parsed_doc)

                for c in chunks_data:
                    session.add(DocumentChunk(
                        document_id=doc.id,
                        chunk_index=c.chunk_index,
                        page_number=c.page_number,
                        start_char=c.start_char,
                        end_char=c.end_char,
                        content=c.content
                    ))

                doc.parse_status = "COMPLETED"
                doc.error_message = None
                await session.commit()
                try:
                    from app.llm.embeddings import GeminiEmbeddingService
                    await GeminiEmbeddingService().ensure_chunks_embedded(session, [doc.id])
                except Exception as emb_err:
                    print(f"[Storage Sync] Deferred embedding for {display_name}: {emb_err}")
                synced_count += 1
                db_by_hash[file_hash] = doc
                print(f"[Storage Sync] Indexed {display_name} -> {len(chunks_data)} chunks created.")

            except Exception as e:
                print(f"[Storage Sync Error] Failed to parse {fname}: {e}")

        # 3. Clean up DB records whose physical file is missing from disk
        disk_path_set = {fpath for _, _, fpath in disk_files}
        for doc in list(db_docs):
            norm_path = os.path.normpath(doc.storage_path) if doc.storage_path else None
            if norm_path and norm_path not in disk_path_set and not os.path.exists(norm_path):
                print(f"[Storage Sync] Cleaning up deleted file record: {doc.filename}")
                await session.execute(delete(Citation).where(Citation.document_id == doc.id))
                await session.execute(delete(TaskDocumentRef).where(TaskDocumentRef.document_id == doc.id))
                await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
                await session.delete(doc)
                removed_count += 1

        await session.commit()

        # Count total remaining
        count_res = await session.execute(select(Document))
        total_remaining = len(count_res.scalars().all())

    return {
        "synced": synced_count,
        "removed": removed_count,
        "total": total_remaining
    }
