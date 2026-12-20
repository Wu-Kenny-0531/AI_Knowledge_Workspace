import hashlib
import json
import os
import shutil
import uuid
from typing import Dict
from sqlalchemy import func, select

from app.core.config import BASE_DIR, settings
from app.db.models import (
    AgentExecution,
    Citation,
    Document,
    DocumentChunk,
    ResearchChatMessage,
    ResearchResult,
    ResearchTask,
    TaskDocumentRef,
)
from app.db.session import AsyncSessionLocal
from app.db.sync import sync_storage_folder

SUPPORTED_SAMPLE_EXTS = {".pdf", ".docx", ".doc", ".txt", ".md"}


async def _seed_from_snapshot(session, snapshot: dict, existing_docs: list) -> None:
    """Restore a pre-generated verified research result snapshot into an empty database."""
    docs_by_name: Dict[str, Document] = {d.filename: d for d in existing_docs}
    orig_chunk_to_db: Dict[str, DocumentChunk] = {}

    # 1. Map or create DocumentChunk rows for every cited chunk in the snapshot
    for sc in snapshot.get("cited_chunks", []):
        fname = sc["filename"]
        doc = docs_by_name.get(fname)
        if not doc:
            doc = Document(
                filename=fname,
                file_type=sc.get("file_type", "pdf"),
                file_size=len(sc["content"].encode("utf-8")),
                file_hash=hashlib.sha256(fname.encode("utf-8")).hexdigest(),
                storage_path="",  # Reference-only excerpt record (full PDF omitted from repo)
                parse_status="COMPLETED",
            )
            session.add(doc)
            await session.flush()
            docs_by_name[fname] = doc

        # Try matching existing chunk in DB first (for bundled PDFs)
        existing_chunks_res = await session.execute(
            select(DocumentChunk).where(DocumentChunk.document_id == doc.id)
        )
        doc_chunks = existing_chunks_res.scalars().all()
        matched_chunk = next(
            (
                ch for ch in doc_chunks
                if ch.chunk_index == sc.get("chunk_index") and ch.page_number == sc.get("page_number")
            ),
            None,
        )
        if not matched_chunk:
            snippet_head = sc["content"][:40]
            matched_chunk = next((ch for ch in doc_chunks if snippet_head in ch.content), None)

        if not matched_chunk:
            matched_chunk = DocumentChunk(
                document_id=doc.id,
                chunk_index=sc.get("chunk_index", 0),
                page_number=sc.get("page_number"),
                content=sc["content"],
            )
            session.add(matched_chunk)
            await session.flush()

        orig_chunk_to_db[sc["orig_chunk_id"]] = matched_chunk

    # 2. Create Task & Execution Logs
    t_info = snapshot["task"]
    task_id = str(uuid.uuid4())
    task = ResearchTask(
        id=task_id,
        topic=t_info["topic"],
        research_questions=t_info["research_questions"],
        output_depth=t_info.get("output_depth", "comprehensive"),
        status=t_info.get("status", "AWAITING_REVIEW"),
    )
    session.add(task)
    await session.flush()

    for doc in docs_by_name.values():
        session.add(TaskDocumentRef(task_id=task_id, document_id=doc.id))

    for ex in snapshot.get("executions", []):
        session.add(
            AgentExecution(
                task_id=task_id,
                step_number=ex["step_number"],
                node_name=ex["node_name"],
                tool_name=ex.get("tool_name"),
                tool_output=ex.get("tool_output"),
                thought_log=ex.get("thought_log"),
            )
        )

    # 3. Create ResearchResult, Citations & Chat History
    r_info = snapshot["result"]
    result_rec = ResearchResult(
        task_id=task_id,
        executive_summary=r_info.get("executive_summary"),
        comparative_analysis=r_info.get("comparative_analysis"),
        contradictions=r_info.get("contradictions"),
        information_gaps=r_info.get("information_gaps"),
        action_recommendations=r_info.get("action_recommendations"),
        full_markdown_report=r_info["full_markdown_report"],
        review_status=r_info.get("review_status", "CONFIRMED"),
    )
    session.add(result_rec)
    await session.flush()

    for c in snapshot.get("citations", []):
        db_chunk = orig_chunk_to_db.get(c.get("orig_chunk_id"))
        doc = docs_by_name.get(c["filename"]) or next(iter(docs_by_name.values()))
        session.add(
            Citation(
                result_id=result_rec.id,
                chunk_id=db_chunk.id if db_chunk else None,
                document_id=db_chunk.document_id if db_chunk else doc.id,
                citation_index=c["citation_index"],
                page_number=c.get("page_number"),
                quoted_snippet=c["quoted_snippet"],
                claim_text=c.get("claim_text"),
                confidence_score=c.get("confidence_score", 1.0),
            )
        )

    for m in snapshot.get("chat_messages", []):
        session.add(
            ResearchChatMessage(
                result_id=result_rec.id,
                role=m["role"],
                content=m["content"],
                citations_json=m.get("citations_json"),
            )
        )

    await session.commit()
    print(f"[Demo Seed] Loaded full demo snapshot: {t_info['topic']}", flush=True)


async def seed_demo_if_empty() -> None:
    """
    Populate bundled sample documents and an initial verified demo research result
    when starting against an empty database (e.g., fresh Render cloud deploy or clean clone).
    Never overwrites existing user data.
    """
    sample_dir = BASE_DIR / "sample_docs"
    upload_dir = str(settings.UPLOAD_DIR)
    os.makedirs(upload_dir, exist_ok=True)

    async with AsyncSessionLocal() as session:
        doc_count = (await session.execute(select(func.count(Document.id)))).scalar() or 0
        result_count = (await session.execute(select(func.count(ResearchResult.id)))).scalar() or 0

    # 1. Copy bundled sample files into UPLOAD_DIR only if no documents exist yet
    if doc_count == 0 and sample_dir.exists():
        copied = 0
        for fname in sorted(os.listdir(sample_dir)):
            ext = os.path.splitext(fname)[1].lower()
            if ext in SUPPORTED_SAMPLE_EXTS:
                src = sample_dir / fname
                dst = os.path.join(upload_dir, fname)
                if not os.path.exists(dst):
                    shutil.copy2(src, dst)
                    copied += 1
        if copied > 0:
            print(f"[Demo Seed] Copied {copied} bundled sample documents into {upload_dir}.", flush=True)
            await sync_storage_folder()

    # 2. Seed demo ResearchResult if no results exist yet
    if result_count == 0:
        async with AsyncSessionLocal() as session:
            docs_res = await session.execute(select(Document).order_by(Document.created_at.asc()))
            docs = docs_res.scalars().all()
            if not docs:
                return

            snapshot_path = sample_dir / "demo_snapshot.json"
            if snapshot_path.exists():
                payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
                snapshots = payload.get("snapshots", [payload]) if isinstance(payload, dict) else payload
                for snap in snapshots:
                    docs_res = await session.execute(select(Document).order_by(Document.created_at.asc()))
                    current_docs = docs_res.scalars().all()
                    await _seed_from_snapshot(session, snap, current_docs)
                return

            # Fallback minimal demo if snapshot is absent
            target_doc = next(
                (d for d in docs if "2024_AI_Knowledge_Workspace_Research" in d.filename),
                docs[0],
            )
            chunks_res = await session.execute(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == target_doc.id)
                .order_by(DocumentChunk.chunk_index.asc())
            )
            chunks = chunks_res.scalars().all()
            if not chunks:
                return

            c1 = chunks[0]
            c2 = chunks[min(1, len(chunks) - 1)]

            def extract_verbatim_quote(text: str, fallback_len: int = 120) -> str:
                lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) > 20]
                return (lines[1] if len(lines) > 1 else lines[0])[:fallback_len] if lines else text[:fallback_len]

            task_id = str(uuid.uuid4())
            task = ResearchTask(
                id=task_id,
                topic="企業知識管理系統的自主 AI 代理架構與嚴格溯源機制（示範報告）",
                research_questions="1. 自主型 AI 研究系統如何兼顧隱私與跨文件查證準確度？",
                output_depth="comprehensive",
                status="AWAITING_REVIEW",
            )
            session.add(task)
            await session.flush()

            result_rec = ResearchResult(
                task_id=task_id,
                executive_summary="本示範報告展示系統的嚴格來源查證機制 [1]。",
                full_markdown_report="# 示範報告\n\n系統強制核實所有引用來源 [1][2]。",
                review_status="DRAFT",
            )
            session.add(result_rec)
            await session.flush()

            session.add_all([
                Citation(
                    result_id=result_rec.id,
                    chunk_id=c1.id,
                    document_id=target_doc.id,
                    citation_index=1,
                    page_number=c1.page_number,
                    quoted_snippet=extract_verbatim_quote(c1.content),
                    claim_text="頁面級溯源與引文交叉驗證。",
                ),
                Citation(
                    result_id=result_rec.id,
                    chunk_id=c2.id,
                    document_id=target_doc.id,
                    citation_index=2,
                    page_number=c2.page_number,
                    quoted_snippet=extract_verbatim_quote(c2.content),
                    claim_text="本機模型與雲端模型權衡。",
                ),
            ])
            await session.commit()
