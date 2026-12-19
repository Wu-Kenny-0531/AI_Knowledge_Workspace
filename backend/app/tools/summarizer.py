from typing import List, Optional
from pydantic import BaseModel, Field
from app.llm.base import BaseLLMClient
from app.core.security import wrap_untrusted_content

class DocumentSummarySchema(BaseModel):
    executive_summary: str = Field(description="核心概述（150-300字）")
    key_findings: List[str] = Field(description="主要發現與關鍵重點條列（3-5點）")
    main_topics: List[str] = Field(description="主要涵蓋的主題標籤")
    conclusions: str = Field(description="文獻的核心結論與主張")

class DocumentSummarizer:
    def __init__(self, llm_client: BaseLLMClient):
        self.llm = llm_client

    async def summarize_chunks(
        self, 
        filename: str, 
        chunks_content: List[dict]
    ) -> DocumentSummarySchema:
        """
        Summarize a document using its structured chunks.
        chunks_content format: [{'page_number': int, 'content': str}]
        """
        # Sample head + tail (pre-reference conclusion) chunks for long documents
        if len(chunks_content) <= 15:
            sampled_chunks = chunks_content
        else:
            sampled_chunks = chunks_content[:10] + chunks_content[-5:]

        context_parts = []
        for c in sampled_chunks:
            context_parts.append(
                wrap_untrusted_content(
                    content=c["content"], 
                    doc_name=filename, 
                    page_number=c.get("page_number")
                )
            )

        combined_context = "\n\n".join(context_parts)

        prompt = (
            f"請閱讀以下文件內容，並根據內文產出客觀、結構化的文件摘要與重點分析。\n"
            f"所有論點必須完全依據提供的文件內容，不可捏造無中生有的資訊。\n\n"
            f"【待分析文件內容】：\n"
            f"{combined_context}\n\n"
            f"請以繁體中文回傳結構化 JSON 結果。"
        )

        system_prompt = (
            "你是一位嚴謹客觀的文獻分析專家。你的任務是閱讀使用者提供的文獻段落，"
            "並產出清晰、專業、忠實於原文的結構化摘要。"
        )

        return await self.llm.generate_structured(
            prompt=prompt,
            schema=DocumentSummarySchema,
            system_prompt=system_prompt,
            temperature=0.1
        )
