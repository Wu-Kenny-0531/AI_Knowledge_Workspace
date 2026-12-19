import difflib
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.models import DocumentChunk

class CitationVerificationResult(BaseModel):
    citation_index: int
    chunk_id: Optional[str]
    document_id: Optional[str]
    filename: Optional[str]
    page_number: Optional[int]
    quoted_snippet: str
    claim_text: Optional[str]
    is_verified: bool
    confidence_score: float
    match_type: str  # EXACT, HIGH_CONFIDENCE, LOW_CONFIDENCE, CHUNK_NOT_FOUND
    status_message: str

class CitationChecker:
    @staticmethod
    def calculate_match_ratio(quote: str, chunk_text: str) -> float:
        """
        Calculates string match ratio between quote snippet and chunk content.
        Normalizes whitespaces and casing.
        """
        if not quote or not chunk_text:
            return 0.0

        q_norm = " ".join(quote.strip().lower().split())
        c_norm = " ".join(chunk_text.strip().lower().split())

        # Exact substring check
        if q_norm in c_norm:
            return 1.0

        # Sequence matcher for partial or minor OCR/spacing differences
        matcher = difflib.SequenceMatcher(None, q_norm, c_norm)
        # Find longest matching block
        match = matcher.find_longest_match(0, len(q_norm), 0, len(c_norm))
        if match.size > 0:
            ratio = match.size / len(q_norm)
            return round(ratio, 3)

        return round(matcher.quick_ratio(), 3)

    @classmethod
    async def verify_citations(
        cls, 
        session: AsyncSession, 
        citations: List[Dict[str, Any]]
    ) -> List[CitationVerificationResult]:
        """
        Pure code-based strict verification of all generated citations against SQLite chunks.
        """
        results: List[CitationVerificationResult] = []

        for cite in citations:
            idx = cite.get("citation_index", 1)
            chunk_id = cite.get("chunk_id")
            quote = cite.get("quoted_snippet", "").strip()
            claimed_page = cite.get("page_number")

            if not chunk_id:
                results.append(CitationVerificationResult(
                    citation_index=idx,
                    chunk_id=None,
                    document_id=cite.get("document_id"),
                    filename=cite.get("filename"),
                    page_number=claimed_page,
                    quoted_snippet=quote,
                    claim_text=cite.get("claim_text"),
                    is_verified=False,
                    confidence_score=0.0,
                    match_type="CHUNK_NOT_FOUND",
                    status_message="缺乏原始 Chunk ID 標註，無法追溯來源。"
                ))
                continue

            # Fetch chunk from DB
            q_res = await session.execute(
                select(DocumentChunk).where(DocumentChunk.id == chunk_id)
            )
            db_chunk = q_res.scalar_one_or_none()

            if not db_chunk:
                results.append(CitationVerificationResult(
                    citation_index=idx,
                    chunk_id=chunk_id,
                    document_id=cite.get("document_id"),
                    filename=cite.get("filename"),
                    page_number=claimed_page,
                    quoted_snippet=quote,
                    claim_text=cite.get("claim_text"),
                    is_verified=False,
                    confidence_score=0.0,
                    match_type="CHUNK_NOT_FOUND",
                    status_message="來源 Chunk 在資料庫中不存在，疑似捏造。"
                ))
                continue

            # Compare quote with actual chunk content
            ratio = cls.calculate_match_ratio(quote, db_chunk.content)
            actual_page = db_chunk.page_number

            if ratio >= 0.85:
                match_type = "EXACT" if ratio == 1.0 else "HIGH_CONFIDENCE"
                is_verified = True
                status_msg = f"驗證通過：引文與原始段落匹配度達 {int(ratio * 100)}%（第 {actual_page} 頁）。"
            elif ratio >= 0.50:
                match_type = "LOW_CONFIDENCE"
                is_verified = True
                status_msg = f"部分吻合：引文與原始段落匹配度為 {int(ratio * 100)}%（第 {actual_page} 頁），建議手動查對。"
            else:
                match_type = "LOW_CONFIDENCE"
                is_verified = False
                status_msg = f"警告：引文與原始文字差異過大（匹配度僅 {int(ratio * 100)}%），標記為待查證。"

            results.append(CitationVerificationResult(
                citation_index=idx,
                chunk_id=chunk_id,
                document_id=db_chunk.document_id,
                filename=cite.get("filename"),
                page_number=actual_page or claimed_page,
                quoted_snippet=quote,
                claim_text=cite.get("claim_text"),
                is_verified=is_verified,
                confidence_score=ratio,
                match_type=match_type,
                status_message=status_msg
            ))

        return results
