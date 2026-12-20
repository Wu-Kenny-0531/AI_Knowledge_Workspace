import datetime
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.agent.state import ResearchAgentState
from app.db.models import Document
from app.llm.base import BaseLLMClient, LLMAuthenticationError
from app.tools.retriever import KnowledgeRetriever, RetrievedChunk
from app.tools.extractor import InformationExtractor


class StudyPlanSchema(BaseModel):
    sub_questions: List[str] = Field(description="保留並細化為 2-4 個具體研究子問題（繁體中文）")
    search_queries: List[str] = Field(
        description="為跨語言檢索設計 4-6 組中英文檢索關鍵詞與短語（必須包含英文學術專有名詞以利命中英文論文）"
    )
    plan_steps: List[str] = Field(description="依序執行的分析研究計畫步驟（3-4步）")


class ContradictionAndGapSchema(BaseModel):
    contradictions: List[str] = Field(description="不同文獻或段落之間存在的矛盾點、取捨權衡或歧異主張")
    information_gaps: List[str] = Field(description="文獻資料中尚未充分解答、待深入驗證或欠缺之處")


class ReportSynthesisSchema(BaseModel):
    executive_summary: str = Field(description="精煉且包含關鍵結論與出處標記的執行摘要（約 250-450 字）")
    comparative_analysis: str = Field(description="跨文獻方法、觀點與實證比較分析（含結構化對比）")
    contradictions: str = Field(description="跨文獻矛盾與觀點分歧深度整理")
    information_gaps: str = Field(description="現有文獻之限制與待補足資訊缺口分析")
    full_markdown_report: str = Field(
        description="完整、深入且結構嚴謹的 Markdown 研究報告，必須詳述具體文獻方法、分類框架、案例與未來方向，並於論述處標註 [1], [2] 引用"
    )
    action_recommendations: str = Field(description="後續可繼續研究方向與具體落地行動建議")


def create_log(step: int, node: str, message: str, tool: Optional[str] = None, data: Optional[dict] = None) -> dict:
    return {
        "step": step,
        "node": node,
        "tool": tool,
        "message": message,
        "data": data,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


class AgentNodes:
    def __init__(self, llm_client: BaseLLMClient, retriever_factory):
        self.llm = llm_client
        self.retriever_factory = retriever_factory

    async def plan_node(self, state: ResearchAgentState) -> Dict[str, Any]:
        """Node 1: Understand task, inspect selected document titles, and generate bilingual study plan."""
        step = state.get("iteration_count", 0) + 1
        topic = state["topic"]
        questions = state["research_questions"]
        doc_ids = state.get("document_ids", [])
        depth = state.get("output_depth", "comprehensive")

        # Look up selected document names so planner knows languages/domains
        doc_names: List[str] = []
        if doc_ids:
            async with self.retriever_factory() as session:
                res = await session.execute(select(Document.filename).where(Document.id.in_(doc_ids)))
                doc_names = [row[0] for row in res.all()]

        plan_depth_notes = {
            "quick": "以快速提煉核心結論為目標，擬定 2-3 個高效執行步驟。",
            "comparative": "以跨文獻觀點比對與橫向分析為核心目標，著重不同文獻的異同比對步驟。",
            "comprehensive": "以產出全方位、高嚴謹度的深度學術/研究長篇報告為目標，擬定詳盡的多階段推論、骨架掃描與查證步驟。",
        }
        plan_note = plan_depth_notes.get(depth, plan_depth_notes["comprehensive"])
        docs_text = "\n".join(f"- {name}" for name in doc_names) if doc_names else "（全知識庫）"

        prompt = (
            f"使用者提出以下研究任務：\n"
            f"【研究主題】：{topic}\n"
            f"【使用者原始問題】：\n{chr(10).join(questions)}\n"
            f"【已勾選文獻清單】：\n{docs_text}\n"
            f"【研究深度規劃目標】：{plan_note}\n\n"
            f"請完成以下規劃：\n"
            f"1. 將研究問題細化為 2-4 個保留原意且可查證的 `sub_questions`。\n"
            f"2. 針對已勾選文獻的語言（特別注意英文學術論文與中文檔案），設計 4-6 組 `search_queries`：\n"
            f"   必須包含英文核心專有名詞、技術詞彙與相關研究方向詞組（例如 progress, taxonomy, challenges, future directions, applications 等），確保跨語言檢索精準命中。\n"
            f"3. 擬定 3-4 個 `plan_steps`。"
        )

        plan_res = await self.llm.generate_structured(
            prompt=prompt,
            schema=StudyPlanSchema,
            system_prompt="你是一位擅長跨語言文獻檢索與系統性研究規劃的資深研究專家。",
        )

        # Preserve user's original questions + refined sub_questions without duplicates
        merged_questions: List[str] = []
        for q in list(questions) + list(plan_res.sub_questions):
            q_clean = q.strip()
            if q_clean and q_clean not in merged_questions:
                merged_questions.append(q_clean)

        search_queries = [sq.strip() for sq in plan_res.search_queries if sq and sq.strip()]
        if not search_queries:
            search_queries = [topic] + merged_questions

        log = create_log(
            step=step,
            node="PlanNode",
            tool="StudyPlanner",
            message=f"已完成跨語言研究規劃，共擬定 {len(plan_res.plan_steps)} 項步驟與 {len(search_queries)} 組中英檢索關鍵詞。",
            data={
                "plan": plan_res.plan_steps,
                "sub_questions": merged_questions[:4],
                "search_queries": search_queries,
            },
        )

        return {
            "plan": plan_res.plan_steps,
            "research_questions": merged_questions[:4],
            "search_queries": search_queries,
            "logs": [log],
            "iteration_count": step,
        }

    async def retrieve_node(self, state: ResearchAgentState) -> Dict[str, Any]:
        """Node 2: Hybrid semantic + lexical retrieval + document skeleton scanning."""
        step = state.get("iteration_count", 0) + 1
        topic = state["topic"]
        questions = state["research_questions"]
        search_queries = state.get("search_queries", [])
        doc_ids = state["document_ids"]
        depth = state.get("output_depth", "comprehensive")

        depth_budgets = {
            "quick": {"per_doc_k": 2, "max_total": 10, "head_k": 1, "tail_k": 1},
            "comparative": {"per_doc_k": 3, "max_total": 16, "head_k": 2, "tail_k": 2},
            "comprehensive": {"per_doc_k": 4, "max_total": 24, "head_k": 2, "tail_k": 2},
        }
        budget = depth_budgets.get(depth, depth_budgets["comprehensive"])

        all_queries = []
        for q in [topic] + list(search_queries) + list(questions):
            q_clean = q.strip()
            if q_clean and q_clean not in all_queries:
                all_queries.append(q_clean)

        merged_chunks: List[RetrievedChunk] = []
        seen_ids = set()

        async with self.retriever_factory() as session:
            retriever = KnowledgeRetriever(session)

            # 1. Hybrid semantic + lexical balanced retrieval across all selected docs
            balanced_chunks = await retriever.retrieve_balanced(
                queries=all_queries[:8],
                document_ids=doc_ids,
                per_doc_k=budget["per_doc_k"],
                max_total=budget["max_total"],
            )
            for c in balanced_chunks:
                if c.chunk_id not in seen_ids:
                    merged_chunks.append(c)
                    seen_ids.add(c.chunk_id)

            # 2. Structural skeleton scan (Abstract/Intro + Conclusion/Future Work before References)
            skeleton_chunks = await retriever.retrieve_document_skeleton(
                document_ids=doc_ids,
                head_k=budget["head_k"],
                tail_k=budget["tail_k"],
            )

            # Prioritize skeleton chunks for documents that actually scored well or need structural anchor,
            # capping skeleton additions so total chunks stays within context budget
            max_skeleton_add = min(12, max(4, len(doc_ids) * 2))
            skeleton_added = 0
            # Sort skeleton chunks: put chunks from docs already high-scoring first, then cover remaining docs
            doc_top_score: Dict[str, float] = {}
            for c in balanced_chunks:
                doc_top_score[c.document_id] = max(doc_top_score.get(c.document_id, 0.0), c.score)
            skeleton_chunks.sort(key=lambda c: doc_top_score.get(c.document_id, 0.0), reverse=True)

            for sc in skeleton_chunks:
                if skeleton_added >= max_skeleton_add:
                    break
                if sc.chunk_id not in seen_ids:
                    merged_chunks.append(sc)
                    seen_ids.add(sc.chunk_id)
                    skeleton_added += 1

        all_retrieved = [c.model_dump() for c in merged_chunks]
        unique_docs = list(dict.fromkeys(c.filename for c in merged_chunks))
        preview = [
            {
                "filename": c.filename,
                "page_number": c.page_number,
                "score": c.score,
                "is_skeleton": c.is_skeleton,
                "snippet": c.content[:120] + ("…" if len(c.content) > 120 else ""),
            }
            for c in merged_chunks[:12]
        ]

        log = create_log(
            step=step,
            node="RetrieveNode",
            tool="HybridKnowledgeRetriever",
            message=(
                f"已完成語意＋關鍵詞混合檢索與文章首尾骨架掃描，從 {len(unique_docs)} 份文獻"
                f"（{', '.join(unique_docs[:4])}{'…' if len(unique_docs) > 4 else ''}）"
                f"共取得 {len(all_retrieved)} 個高相關切塊。"
            ),
            data={"chunk_count": len(all_retrieved), "documents": unique_docs, "retrieved_preview": preview},
        )

        return {
            "retrieved_chunks": all_retrieved,
            "logs": [log],
            "iteration_count": step,
        }

    async def extract_node(self, state: ResearchAgentState) -> Dict[str, Any]:
        """Node 3: Batch-extract substantive factual claims with exact citations and page numbers."""
        step = state.get("iteration_count", 0) + 1
        topic = state["topic"]
        questions = state["research_questions"]
        chunks = state.get("retrieved_chunks", [])

        extractor = InformationExtractor(self.llm)
        chunk_models = [RetrievedChunk(**c) for c in chunks]

        # Prioritize highest-scoring + skeleton chunks first, then process in batches of 8
        # so every retrieved chunk is thoroughly read without redundant LLM calls.
        combined_question = (
            f"研究主題：{topic}\n"
            f"核心研究問題：\n" + "\n".join(f"- {q}" for q in questions)
        )

        all_findings: List[Dict[str, Any]] = []
        seen_keys = set()
        batch_size = 8
        last_batch_error: Optional[Exception] = None

        for start in range(0, len(chunk_models), batch_size):
            batch = chunk_models[start : start + batch_size]
            try:
                res = await extractor.extract_for_question(combined_question, batch)
                for f in res.findings:
                    key = (f.chunk_id, (f.quoted_snippet or "")[:60].strip().lower())
                    if key not in seen_keys:
                        seen_keys.add(key)
                        all_findings.append(f.model_dump())
            except LLMAuthenticationError:
                raise
            except Exception as batch_err:
                last_batch_error = batch_err
                print(
                    f"[ExtractNode] Batch {start // batch_size + 1} skipped after error: {batch_err}",
                    flush=True,
                )

        if not all_findings and last_batch_error and not chunk_models:
            raise last_batch_error

        # Fallback recovery if strict query yielded 0 findings: extract key themes from top/skeleton chunks
        if not all_findings and chunk_models:
            recovery_prompt = (
                f"請針對研究主題「{topic}」檢視以下文獻片段。"
                f"如果片段與主題相關，請萃取出核心重點與真實引文；"
                f"若片段與主題完全無關，請簡述這些文獻實際涵蓋的主題並附上原文引文，以便誠實回報。"
            )
            res = await extractor.extract_for_question(recovery_prompt, chunk_models[:8])
            for f in res.findings:
                key = (f.chunk_id, (f.quoted_snippet or "")[:60].strip().lower())
                if key not in seen_keys:
                    seen_keys.add(key)
                    all_findings.append(f.model_dump())

        log = create_log(
            step=step,
            node="ExtractNode",
            tool="InformationExtractor",
            message=f"已從 {len(chunk_models)} 個檢索切塊中萃取出 {len(all_findings)} 項可溯源的事實主張與精確引文。",
            data={"findings_count": len(all_findings)},
        )

        return {
            "extracted_findings": all_findings,
            "logs": [log],
            "iteration_count": step,
        }

    async def analyze_contradictions_node(self, state: ResearchAgentState) -> Dict[str, Any]:
        """Node 4: Analyze contradictions, consensus and information gaps across all findings."""
        step = state.get("iteration_count", 0) + 1
        findings = state.get("extracted_findings", [])
        topic = state["topic"]

        if not findings:
            log = create_log(
                step=step,
                node="AnalyzeContradictionsNode",
                tool="ResearchAnalyzer",
                message="因無足夠事實依據，略過矛盾比對並標記為待補充資料。",
                data={"contradictions": [], "information_gaps": ["所選文獻中缺乏與研究主題直接相關之實證資料。"]},
            )
            return {
                "contradictions": [],
                "information_gaps": ["所選文獻中缺乏與研究主題直接相關之實證資料。"],
                "logs": [log],
                "iteration_count": step,
            }

        findings_summary = "\n".join(
            [
                f"- [{f['filename']} P.{f.get('page_number')}]: {f['claim']} (引文: \"{f['quoted_snippet']}\")"
                for f in findings[:24]
            ]
        )

        prompt = (
            f"【研究主題】：{topic}\n\n"
            f"【已萃取之事實主張與引文清單（共 {min(len(findings), 24)} 項）】：\n{findings_summary}\n\n"
            f"請比對以上不同文獻之間的觀點並以繁體中文輸出：\n"
            f"1. `contradictions`：找出不同文獻、研究方法或論述之間的矛盾點、取捨權衡（trade-offs）、限制或分歧（請點名具體文獻來源）。\n"
            f"2. `information_gaps`：找出目前文獻資料尚待解決的研究挑戰、未充分解答之問題或未來需要補充的方向。"
        )

        res = await self.llm.generate_structured(
            prompt=prompt,
            schema=ContradictionAndGapSchema,
            system_prompt="你是一位擅長批判性思維與多文獻矩陣比對的資深研究員。",
        )

        log = create_log(
            step=step,
            node="AnalyzeContradictionsNode",
            tool="ResearchAnalyzer",
            message=f"完成跨文獻矛盾與缺口分析，挖掘出 {len(res.contradictions)} 項觀點衝突/權衡與 {len(res.information_gaps)} 項資訊缺口。",
            data={"contradictions": res.contradictions, "information_gaps": res.information_gaps},
        )

        return {
            "contradictions": res.contradictions,
            "information_gaps": res.information_gaps,
            "logs": [log],
            "iteration_count": step,
        }

    async def synthesize_node(self, state: ResearchAgentState) -> Dict[str, Any]:
        """Node 5: Synthesize thorough, deeply grounded research report with strict citations [1], [2]."""
        step = state.get("iteration_count", 0) + 1
        topic = state["topic"]
        questions = state.get("research_questions", [])
        findings = state.get("extracted_findings", [])
        contradictions = state.get("contradictions", [])
        gaps = state.get("information_gaps", [])
        depth = state.get("output_depth", "comprehensive")

        # Assign citation numbers [1], [2], ... up to 20 citations
        citations_list = []
        findings_annotated = []
        for idx, f in enumerate(findings[:20], start=1):
            cite_item = {
                "citation_index": idx,
                "chunk_id": f.get("chunk_id"),
                "document_id": f.get("document_id"),
                "filename": f.get("filename"),
                "page_number": f.get("page_number"),
                "quoted_snippet": f.get("quoted_snippet"),
                "claim_text": f.get("claim"),
            }
            citations_list.append(cite_item)
            findings_annotated.append(
                f"[{idx}] {f['claim']} (來源: {f['filename']} 第 {f.get('page_number')} 頁, 原文: \"{f.get('quoted_snippet')}\")"
            )

        findings_text = "\n".join(findings_annotated)
        contra_text = "\n".join([f"- {c}" for c in contradictions]) if contradictions else "（暫無明顯對立矛盾）"
        gap_text = "\n".join([f"- {g}" for g in gaps]) if gaps else "（待進一步盤點）"

        if not citations_list:
            prompt = (
                f"【研究主題】：{topic}\n"
                f"【現況】：在目前勾選的知識庫文件中，未能檢索到可直接支持本主題的事實依據。\n"
                f"請誠實明確說明『目前所選文獻資料不足以回答此研究主題』，指出缺少哪些資料，嚴禁自行編造任何文獻內容或未經佐證的結論。"
            )
        else:
            depth_guides = {
                "quick": (
                    "【產出深度要求】：快速整理型（約 600–1,000 字）。"
                    "重點在精簡扼要，直接條列各文獻核心論點、具體發現與關鍵結論，每個要點皆須附帶 [N] 引用標號。"
                ),
                "comparative": (
                    "【產出深度要求】：觀點比較型（約 1,200–2,200 字）。"
                    "重點在跨文獻橫向比較，必須在報告中包含一個 Markdown 比較表格（比較不同文獻的研究重點、方法/架構、優勢與限制），"
                    "並深入剖析共識、歧異與取捨權衡，每項論述皆須標註 [N] 引用。"
                ),
                "comprehensive": (
                    "【產出深度要求】：深度研究型（請撰寫 **2,000～3,500 字以上** 結構完整、內容紮實的專業長篇報告，禁止只寫空泛短段落）。\n"
                    "報告內文 (`full_markdown_report`) 必須具體展開以下五大章節，並充分消化所有可引用的事實主張 [1]～["
                    f"{len(citations_list)}]:\n"
                    "  - **一、執行摘要與研究脈絡**：總結核心發現與研究問題之回答。\n"
                    "  - **二、文獻核心進展、方法架構與實證重點剖析**：依主題或文獻別深入拆解具體模型、資料分類法（Taxonomy）、應用場域與成效數據（切忌只寫標題或一句話帶過）。\n"
                    "  - **三、跨文獻比較矩陣與矛盾權衡分析**：使用 Markdown 表格對比各文獻/方案差異，並分析核心矛盾與技術取捨。\n"
                    "  - **四、現有研究限制與資訊缺口**：具體指出目前文獻尚未解決之瓶頸（如資料品質、評估基準、合規性等）。\n"
                    "  - **五、未來可繼續研究方向與具體行動建議**：結合文獻提出的 Future Work，給出具體可執行的後續研究路線圖。"
                ),
            }
            depth_guide = depth_guides.get(depth, depth_guides["comprehensive"])

            prompt = (
                f"【研究主題】：{topic}\n"
                f"【需回答的研究問題】：\n" + "\n".join(f"- {q}" for q in questions) + "\n\n"
                f"{depth_guide}\n\n"
                f"【可引用的事實主張與來源清單（共 {len(citations_list)} 筆）】：\n{findings_text}\n\n"
                f"【已識別的跨文獻矛盾與權衡】：\n{contra_text}\n\n"
                f"【已識別的資訊缺口與未來方向線索】：\n{gap_text}\n\n"
                f"【嚴格撰寫規範】：\n"
                f"1. 內文必須以**繁體中文**撰寫，盡可能完整運用上述 [1]～[{len(citations_list)}] 的所有具體事實、專有名詞、方法與案例，不要遺漏關鍵細節。\n"
                f"2. 報告內文中，每提出一項源自文獻的事實、分類、數據或未來研究方向，**必須在句末明確標註對應的引用編號**，例如 [1] 或 [2][5]。\n"
                f"3. 嚴格禁止捏造任何不在上述清單中的引用標號或無根據的數據。\n"
                f"4. 若某個子問題在現有引文清單中缺乏足夠依據，請在『資訊缺口』章節中明確指出。"
            )

        res = await self.llm.generate_structured(
            prompt=prompt,
            schema=ReportSynthesisSchema,
            system_prompt=(
                "你是一位撰寫深度學術綜述與企業研究報告的首席研究分析師。"
                "你的強項是將多篇中英文文獻的具體方法、分類體系、實證結果與未來方向，"
                "組織成結構清晰、內容充實、論據嚴謹且句句可溯源的深度長篇報告。"
            ),
        )

        full_report_text = res.full_markdown_report
        # If comprehensive mode has rich citations but JSON output compressed the report, expand via pure Markdown generation
        if depth == "comprehensive" and len(citations_list) >= 6 and len(full_report_text) < 1800:
            expand_prompt = (
                f"你剛才為研究主題「{topic}」產出了一份篇幅偏短的報告草稿。\n"
                f"請將它擴寫為一份 **2,500～4,000 字的完整深度研究報告**（純 Markdown 格式，不要包 JSON）：\n"
                f"- 保留並深入展開五大章節（執行摘要、文獻核心進展與技術架構剖析、跨文獻比較矩陣表與矛盾權衡、研究限制與資訊缺口、未來研究方向與落地建議）。\n"
                f"- 請務必充分寫出每份文獻中的具體方法、分類架構、評估基準（如資料集/指標）、實驗發現與限制，避免空泛結論。\n"
                f"- 每項論述必須嚴格保留並標註下列清單中的真實引用編號 [1]～[{len(citations_list)}]，嚴禁捏造未列出的編號。\n\n"
                f"【原始草稿】：\n{full_report_text}\n\n"
                f"【可引用事實清單】：\n{findings_text}\n\n"
                f"【跨文獻矛盾與權衡】：\n{contra_text}\n\n"
                f"【資訊缺口】：\n{gap_text}"
            )
            try:
                expanded = await self.llm.generate(
                    prompt=expand_prompt,
                    system_prompt="你是一位擅長撰寫深度學術綜述與產業研究報告的首席分析師，只依據提供的引文事實展開詳細論證。",
                    temperature=0.25,
                )
                if expanded and len(expanded.strip()) > len(full_report_text) and not expanded.startswith("[Mock Summary]"):
                    full_report_text = expanded.strip()
            except Exception as exp_err:
                print(f"[SynthesizeNode] Report expansion skipped due to error: {exp_err}", flush=True)

        log = create_log(
            step=step,
            node="SynthesizeNode",
            tool="ReportGenerator",
            message=f"已產出深度研究報告（{len(full_report_text)} 字），共編織 {len(citations_list)} 個原始引用標籤，等待使用者審閱確認。",
            data={"citation_count": len(citations_list), "report_length": len(full_report_text)},
        )

        return {
            "executive_summary": res.executive_summary,
            "comparative_analysis": res.comparative_analysis,
            "action_recommendations": res.action_recommendations,
            "full_report": full_report_text,
            "citations": citations_list,
            "status": "AWAITING_REVIEW",
            "logs": [log],
            "iteration_count": step,
        }
