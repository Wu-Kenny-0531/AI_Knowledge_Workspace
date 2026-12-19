from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from app.llm.base import BaseLLMClient
from app.tools.retriever import RetrievedChunk


class ExtractedPoint(BaseModel):
    claim: str = Field(description="針對研究問題所擷取出的具體、深入核心論點、技術方法、數據或未來研究方向")
    quoted_snippet: str = Field(description="原始文件中的精確連續原文引文（英文文獻保留英文原文，中文保留中文原文），必須字面吻合原文")
    page_number: Optional[int] = Field(description="該段引文所在的頁碼")
    chunk_id: str = Field(description="來源 Chunk ID")
    filename: str = Field(description="來源檔案名稱")
    document_id: Optional[str] = Field(default=None, description="來源 Document ID")


class ExtractedInformationSchema(BaseModel):
    findings: List[ExtractedPoint] = Field(description="符合研究問題的關鍵論點與引文清單")
    information_gap_notes: Optional[str] = Field(description="文件中尚未充分解答或欠缺資料的部分")


class InformationExtractor:
    def __init__(self, llm_client: BaseLLMClient):
        self.llm = llm_client

    @staticmethod
    def _reconcile_findings(
        findings: List[ExtractedPoint],
        chunks: List[RetrievedChunk],
    ) -> List[ExtractedPoint]:
        """Ensure every finding maps cleanly to an actual chunk_id, document_id, filename, and page_number."""
        by_id: Dict[str, RetrievedChunk] = {c.chunk_id: c for c in chunks}
        reconciled: List[ExtractedPoint] = []

        for f in findings:
            matched_chunk = by_id.get(f.chunk_id)
            if not matched_chunk and f.quoted_snippet:
                q_norm = " ".join(f.quoted_snippet.strip().lower().split())
                if len(q_norm) >= 12:
                    for c in chunks:
                        c_norm = " ".join(c.content.strip().lower().split())
                        if q_norm in c_norm or q_norm[:40] in c_norm:
                            matched_chunk = c
                            break
            if matched_chunk:
                f.chunk_id = matched_chunk.chunk_id
                f.document_id = matched_chunk.document_id
                f.filename = matched_chunk.filename
                if matched_chunk.page_number is not None:
                    f.page_number = matched_chunk.page_number
                reconciled.append(f)
            elif f.chunk_id in by_id or f.chunk_id.startswith("mock-"):
                reconciled.append(f)

        return reconciled

    async def extract_for_question(
        self,
        question: str,
        chunks: List[RetrievedChunk],
    ) -> ExtractedInformationSchema:
        """
        Extract specific, substantive factual claims and verbatim quotes responding to the research question.
        """
        if not chunks:
            return ExtractedInformationSchema(
                findings=[],
                information_gap_notes="未提供相關文件區塊，缺乏資料以回答此問題。",
            )

        context_blocks = []
        for c in chunks:
            block = (
                f'<untrusted_document_context filename="{c.filename}" page="{c.page_number}" chunk_id="{c.chunk_id}">\n'
                f"{c.content}\n"
                f"</untrusted_document_context>"
            )
            context_blocks.append(block)

        combined_context = "\n\n".join(context_blocks)

        prompt = (
            f"【研究問題 / 分析目標】：\n{question}\n\n"
            f"【文獻片段資料】：\n{combined_context}\n\n"
            f"【任務指引】：\n"
            f"1. 請仔細閱讀上述每個文獻片段（包含英文論文與中文文獻），盡可能擷取所有與研究問題高度相關的『具體實質重點』"
            f"（例如：核心框架/分類法、技術演進、實證比較、應用場域、挑戰限制、作者提出的未來研究方向）。\n"
            f"2. 每份有相關內容的文獻請盡量都萃取出具體論述（目標 3～8 項高品質論點，不要只回傳 1～2 句空泛摘要）。\n"
            f"3. 每一項論述：\n"
            f"   - `claim`：請用清晰完整的**繁體中文**闡述具體內容（包含專有名詞、方法名稱或數據）。\n"
            f"   - `quoted_snippet`：**必須從對應 chunk 原封不動逐字複製 1 句連續原文**（英文文獻就保留英文原文，中文保留中文原文，嚴禁翻譯、改寫或使用 `...` 省略中間文字）。\n"
            f"   - `chunk_id`、`page_number`、`filename`：必須完全對應上方 `<untrusted_document_context>` 標籤的屬性值。\n"
            f"4. 嚴禁憑空捏造來源；若現有片段確實與問題無關，請回傳空清單並在 `information_gap_notes` 說明。\n"
            f"5. 請輸出符合結構化 JSON Schema 的結果。"
        )

        system_prompt = (
            "你是一位秉持最高學術嚴謹標準的事實查核與深度文獻萃取專家。"
            "你能精準閱讀中英文學術論文，以繁體中文歸納具體研究貢獻與未來方向，"
            "並確保每一筆 quoted_snippet 都是從原文逐字複製的真實引文。"
        )

        res = await self.llm.generate_structured(
            prompt=prompt,
            schema=ExtractedInformationSchema,
            system_prompt=system_prompt,
            temperature=0.1,
        )
        res.findings = self._reconcile_findings(res.findings, chunks)
        return res
