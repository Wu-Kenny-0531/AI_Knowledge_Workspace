import json
import os
import shutil
import uuid
from sqlalchemy import func, select

from app.core.config import BASE_DIR, settings
from app.db.models import (
    AgentExecution,
    Citation,
    Document,
    DocumentChunk,
    ResearchResult,
    ResearchTask,
    TaskDocumentRef,
)
from app.db.session import AsyncSessionLocal
from app.db.sync import sync_storage_folder

SUPPORTED_SAMPLE_EXTS = {".pdf", ".docx", ".doc", ".txt", ".md"}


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

    # 2. Seed one grounded demo ResearchResult if no results exist yet
    if result_count == 0:
        async with AsyncSessionLocal() as session:
            docs_res = await session.execute(select(Document).order_by(Document.created_at.asc()))
            docs = docs_res.scalars().all()
            if not docs:
                return

            # Prefer the lightweight architecture PDF or first available document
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

            q1 = extract_verbatim_quote(c1.content)
            q2 = extract_verbatim_quote(c2.content)

            task_id = str(uuid.uuid4())
            task = ResearchTask(
                id=task_id,
                topic="企業知識管理系統的自主 AI 代理架構與嚴格溯源機制（示範報告）",
                research_questions=(
                    "1. 自主型 AI 研究系統如何兼顧隱私與跨文件查證準確度？\n"
                    "2. 本機模型與雲端 API 在工具調用上有何技術矛盾？"
                ),
                output_depth="comprehensive",
                status="AWAITING_REVIEW",
            )
            session.add(task)
            await session.flush()

            for d in docs:
                session.add(TaskDocumentRef(task_id=task_id, document_id=d.id))

            demo_steps = [
                (1, "PlanNode", "StudyPlanner", "已完成跨語言研究規劃，擬定 3 項步驟與雙語檢索關鍵詞。"),
                (2, "RetrieveNode", "HybridKnowledgeRetriever", f"已從知識庫檢索並掃描 {len(docs)} 份示範文獻骨架與相關切塊。"),
                (3, "ExtractNode", "InformationExtractor", "已萃取出可溯源的事實主張與逐字原文引文。"),
                (4, "AnalyzeContradictionsNode", "ResearchAnalyzer", "完成跨文獻矛盾與資訊缺口分析。"),
                (5, "SynthesizeNode", "ReportGenerator", "已產出完整示範研究報告並建立 Citation 驗證標籤。"),
            ]
            for step_no, node_name, tool_name, msg in demo_steps:
                session.add(
                    AgentExecution(
                        task_id=task_id,
                        step_number=step_no,
                        node_name=node_name,
                        tool_name=tool_name,
                        tool_output=json.dumps({"demo": True}, ensure_ascii=False),
                        thought_log=msg,
                    )
                )

            summary_text = (
                "本示範報告展示 AI Knowledge Workspace 的完整運作流程：系統透過自主規劃代理與嚴格來源查證機制，"
                "確保每項論述皆精確對應原始文件頁碼與切塊 [1]，並對比本地模型與雲端 API 在隱私保護與準確度上的權衡 [2]。"
            )
            contra_text = "本機小型模型提供最佳隱私保護，但在遞迴多步工具調用時準確率下降；雲端前沿模型準確度高但存在資料外送與成本考量 [2]。"
            gap_text = "跨時間軸文件修訂衝突之自動化壓力測試與標準化基準仍待進一步研究 [2]。"
            rec_text = "1. 採用混合路由架構兼顧隱私與效能 [2]\n2. 實施 Human-in-the-Loop 人機協作審閱與嚴格引文查核 [1]"

            report_md = (
                "# 企業知識管理系統的自主 AI 代理架構與嚴格溯源機制（示範報告）\n\n"
                "## 一、執行摘要與核心架構\n"
                f"面對多來源且分散的企業研究文獻，自主型知識工作站藉由嚴格的來源追蹤與頁面級定位解決了一般對話系統容易失真的瓶頸 [1]。"
                f"系統透過 LangGraph 狀態機自主規劃檢索與反思步驟，所有結論皆須經程式碼核對原始片段後方可確認入庫 [1]。\n\n"
                "## 二、本機模型與雲端 API 之權衡分析\n"
                "| 評估面向 | 本機模型 (Local Models) | 雲端前沿 API (Cloud APIs) |\n"
                "| :--- | :--- | :--- |\n"
                "| **資料隱私性** | 極高（資料不離機） [2] | 需考量傳輸合規與成本 [2] |\n"
                "| **複雜工具鏈準確度** | 遞迴調用時可能下降 [2] | 高結構化合規率 [2] |\n\n"
                "## 三、研究限制與資訊缺口\n"
                "現有基準測試仍缺乏針對動態修訂文件間矛盾陳述的標準化壓力測試，自動矛盾消解機制是後續重要研究方向 [2]。\n\n"
                "## 四、行動建議\n"
                "建議導入混合路由（Hybrid Routing）與雙向引用查證流程，並可在右上角切換至「🧠 知識圖譜」或「💬 深度追問」親自體驗完整互動功能 [1][2]。"
            )

            result_rec = ResearchResult(
                task_id=task_id,
                executive_summary=summary_text,
                comparative_analysis=contra_text,
                contradictions=contra_text,
                information_gaps=gap_text,
                action_recommendations=rec_text,
                full_markdown_report=report_md,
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
                    quoted_snippet=q1,
                    claim_text="系統透過嚴格的頁面級溯源與引文交叉驗證確保研究結論可信度。",
                ),
                Citation(
                    result_id=result_rec.id,
                    chunk_id=c2.id,
                    document_id=target_doc.id,
                    citation_index=2,
                    page_number=c2.page_number,
                    quoted_snippet=q2,
                    claim_text="本機模型與雲端模型在資料隱私與多步工具調用準確率上存在權衡矛盾。",
                ),
            ])
            await session.commit()
            print(f"[Demo Seed] Initialized demo research result for {target_doc.filename}.", flush=True)
