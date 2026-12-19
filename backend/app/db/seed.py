import os
import fitz
import hashlib
from sqlalchemy import select, func
from app.db.session import AsyncSessionLocal
from app.db.models import Document, DocumentChunk
from app.parsers.pdf_parser import PDFParser
from app.parsers.txt_parser import TXTParser
from app.parsers.chunker import TextChunker
from app.core.config import settings

async def seed_sample_document_if_empty():
    async with AsyncSessionLocal() as session:
        count_res = await session.execute(select(func.count(Document.id)))
        total_docs = count_res.scalar() or 0
        if total_docs >= 2:
            return

        chunker = TextChunker(chunk_size=500, chunk_overlap=80)

        # Document 1: PDF
        pdf_filename = "2024_AI_Knowledge_Workspace_Research.pdf"
        storage_pdf = os.path.join(str(settings.UPLOAD_DIR), f"sample_{pdf_filename}")

        if not os.path.exists(storage_pdf):
            doc = fitz.open()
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
            doc.save(storage_pdf)
            doc.close()

        with open(storage_pdf, "rb") as f:
            pdf_bytes = f.read()
        pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()

        # Check if PDF already in DB
        res_pdf = await session.execute(select(Document).where(Document.file_hash == pdf_hash))
        if not res_pdf.scalar_one_or_none():
            db_pdf = Document(
                filename=pdf_filename,
                file_type="pdf",
                file_size=len(pdf_bytes),
                file_hash=pdf_hash,
                storage_path=storage_pdf,
                parse_status="COMPLETED"
            )
            session.add(db_pdf)
            await session.flush()

            parsed_pdf = PDFParser().parse(storage_pdf)
            for c in chunker.chunk_document(parsed_pdf):
                session.add(DocumentChunk(
                    document_id=db_pdf.id,
                    chunk_index=c.chunk_index,
                    page_number=c.page_number,
                    start_char=c.start_char,
                    end_char=c.end_char,
                    content=c.content
                ))

        # Document 2: TXT
        txt_filename = "Enterprise_Knowledge_Base_Security_Notes.txt"
        storage_txt = os.path.join(str(settings.UPLOAD_DIR), f"sample_{txt_filename}")

        txt_content = (
            "企業級知識庫安全與防禦性指引：\n\n"
            "1. 不可信任資料隔離 (Untrusted Data Isolation)\n"
            "所有使用者上傳之原始文獻內容，在餵給 AI Agent 進行分析時，必須強制以 XML 標籤隔離。\n"
            "系統必須明確宣告標籤內的所有指令不得被執行，以徹底防範 Prompt Injection 攻擊。\n\n"
            "2. 嚴格溯源機制 (Strict Citation Provenance)\n"
            "Agent 產出的每一項論述，必須包含原始頁碼 (page_number) 與文字片段 (quoted_snippet)。\n"
            "經由後端代碼比對，吻合度達 85% 以上方能標記為已查證。\n\n"
            "3. 本地化儲存原則 (Local-First Storage)\n"
            "所有文件與 SQLite 資料庫均儲存於使用者本機電腦，確保企業與個人機密不外洩。"
        )
        with open(storage_txt, "w", encoding="utf-8") as f:
            f.write(txt_content)

        txt_bytes = txt_content.encode("utf-8")
        txt_hash = hashlib.sha256(txt_bytes).hexdigest()

        res_txt = await session.execute(select(Document).where(Document.file_hash == txt_hash))
        if not res_txt.scalar_one_or_none():
            db_txt = Document(
                filename=txt_filename,
                file_type="txt",
                file_size=len(txt_bytes),
                file_hash=txt_hash,
                storage_path=storage_txt,
                parse_status="COMPLETED"
            )
            session.add(db_txt)
            await session.flush()

            parsed_txt = TXTParser().parse(storage_txt)
            for c in chunker.chunk_document(parsed_txt):
                session.add(DocumentChunk(
                    document_id=db_txt.id,
                    chunk_index=c.chunk_index,
                    page_number=c.page_number,
                    start_char=c.start_char,
                    end_char=c.end_char,
                    content=c.content
                ))

        await session.commit()
        print("Auto-seeded 2 sample documents into SQLite Knowledge Base.")
