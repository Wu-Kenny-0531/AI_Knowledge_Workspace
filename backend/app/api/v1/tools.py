from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.db.models import Document, DocumentChunk
from app.llm.factory import get_llm_client
from app.tools.summarizer import DocumentSummarizer, DocumentSummarySchema
from app.tools.retriever import KnowledgeRetriever, RetrievedChunk
from app.tools.extractor import InformationExtractor, ExtractedInformationSchema

router = APIRouter(prefix="/tools", tags=["Analysis Tools"])

class RetrieveRequest(BaseModel):
    query: str
    document_ids: Optional[List[str]] = None
    top_k: int = 5

class ExtractRequest(BaseModel):
    question: str
    document_ids: Optional[List[str]] = None
    top_k: int = 5

@router.post("/summarize/{document_id}", response_model=DocumentSummarySchema)
async def summarize_document(
    document_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Generate structured summary for a document using LLM."""
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.chunks))
        .where(Document.id == document_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="找不到指定文件。")

    chunks_data = [
        {"page_number": c.page_number, "content": c.content}
        for c in sorted(doc.chunks, key=lambda x: x.chunk_index)
    ]

    llm = get_llm_client()
    summarizer = DocumentSummarizer(llm)
    return await summarizer.summarize_chunks(doc.filename, chunks_data)

@router.post("/retrieve", response_model=List[RetrievedChunk])
async def retrieve_chunks(
    req: RetrieveRequest,
    db: AsyncSession = Depends(get_db)
):
    """Retrieve relevant chunks for a research query."""
    retriever = KnowledgeRetriever(db)
    return await retriever.retrieve(
        query=req.query,
        document_ids=req.document_ids,
        top_k=req.top_k
    )

@router.post("/extract", response_model=ExtractedInformationSchema)
async def extract_information(
    req: ExtractRequest,
    db: AsyncSession = Depends(get_db)
):
    """Retrieve chunks and extract factual points with exact citations."""
    retriever = KnowledgeRetriever(db)
    chunks = await retriever.retrieve(
        query=req.question,
        document_ids=req.document_ids,
        top_k=req.top_k
    )

    llm = get_llm_client()
    extractor = InformationExtractor(llm)
    return await extractor.extract_for_question(req.question, chunks)
