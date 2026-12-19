import asyncio
import os
import fitz
from app.db.init_db import init_database
from app.db.session import AsyncSessionLocal
from app.db.models import Document, DocumentChunk
from app.parsers.pdf_parser import PDFParser
from app.parsers.chunker import TextChunker
import hashlib
import uuid
from app.core.config import settings

async def seed_sample_document():
    await init_database()

    # Generate a realistic 2-page sample PDF
    pdf_filename = "2024_AI_Knowledge_Workspace_Research.pdf"
    storage_filename = f"{uuid.uuid4().hex[:8]}_{pdf_filename}"
    storage_path = os.path.join(str(settings.UPLOAD_DIR), storage_filename)

    doc = fitz.open()

    # Page 1
    p1 = doc.new_page()
    p1.insert_text((50, 70), "AI Knowledge Workspace: Architecture & Grounding Study", fontsize=14)
    p1.insert_text((50, 110), 
        "1. Executive Summary\n"
        "In modern knowledge-intensive tasks, users struggle with scattered documents across different\n"
        "formats. The AI Knowledge Workspace addresses this bottleneck by orchestrating autonomous\n"
        "reasoning agents with strict provenance tracking. Unlike traditional Chat-with-PDF systems,\n"
        "our architecture enforces exact page-level grounding and citation cross-verification.",
        fontsize=10
    )
    p1.insert_text((50, 220),
        "2. Core Architectural Principles\n"
        "The workspace operates on three foundational tenets:\n"
        "(a) Zero-hallucination citation: Every factual assertion must link directly to document_id, page,\n"
        "and quote snippet.\n"
        "(b) Autonomous multi-step planning: The agent formulates hypotheses, retrieves chunks, and reflects.\n"
        "(c) Human-in-the-Loop review: Synthesized reports must be verified before persistence.",
        fontsize=10
    )

    # Page 2
    p2 = doc.new_page()
    p2.insert_text((50, 70), "3. Comparative Findings and Contradiction Analysis", fontsize=14)
    p2.insert_text((50, 110),
        "Our experiments reveal a significant contradiction between local and cloud-based models.\n"
        "While local models (such as 8B parameter variants) provide optimal data privacy for sensitive\n"
        "internal documents, their tool-calling accuracy degrades under recursive loops.\n"
        "Conversely, frontier cloud APIs achieve 98% schema compliance but incur latency and operational costs.\n"
        "Therefore, a hybrid routing approach is recommended for enterprise knowledge management.",
        fontsize=10
    )
    p2.insert_text((50, 220),
        "4. Information Gaps & Future Directions\n"
        "Current benchmarks lack standardized stress-tests for conflicting statements across\n"
        "temporal document revisions. Further research into automated contradiction resolution is needed.",
        fontsize=10
    )

    doc.save(storage_path)
    doc.close()

    # Read bytes and hash
    with open(storage_path, "rb") as f:
        content = f.read()
    file_hash = hashlib.sha256(content).hexdigest()

    async with AsyncSessionLocal() as session:
        # Check if already seeded
        from sqlalchemy import select
        res = await session.execute(select(Document).where(Document.file_hash == file_hash))
        if res.scalar_one_or_none():
            print("Sample document already seeded.")
            return

        db_doc = Document(
            filename=pdf_filename,
            file_type="pdf",
            file_size=len(content),
            file_hash=file_hash,
            storage_path=storage_path,
            parse_status="COMPLETED"
        )
        session.add(db_doc)
        await session.flush()

        # Parse & Chunk
        parser = PDFParser()
        parsed = parser.parse(storage_path)
        chunker = TextChunker(chunk_size=500, chunk_overlap=80)
        chunks = chunker.chunk_document(parsed)

        for c in chunks:
            chunk_rec = DocumentChunk(
                document_id=db_doc.id,
                chunk_index=c.chunk_index,
                page_number=c.page_number,
                start_char=c.start_char,
                end_char=c.end_char,
                content=c.content
            )
            session.add(chunk_rec)

        await session.commit()
        print(f"Sample document seeded successfully: {pdf_filename} ({len(chunks)} chunks created across 2 pages).")

if __name__ == "__main__":
    asyncio.run(seed_sample_document())
