import json
import re
from typing import Dict, List, Optional, Tuple
import numpy as np
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Document, DocumentChunk
from app.llm.embeddings import GeminiEmbeddingService

EN_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "what", "which", "when", "where", "how", "why", "who",
    "into", "onto", "about", "over", "under", "between", "through", "such",
    "can", "could", "would", "should", "will", "may", "might", "not", "but",
    "its", "their", "our", "your", "than", "then", "also", "more", "most",
    "other", "some", "any", "all", "each", "both", "one", "two", "use", "using",
}

ZH_STOPWORDS = set(
    "的了和與在是有為何麼哪些可以之中上下嗎呢而及或等對於將把被讓從到由向跟替並但卻既雖然因所以這那它其各每某些該本此"
    "甚麼什麼怎麼如何"
)


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page_number: Optional[int]
    chunk_index: int
    content: str
    score: float
    semantic_score: Optional[float] = None
    is_skeleton: bool = False


def _extract_query_features(query: str) -> Tuple[List[str], List[str]]:
    """Extract normalized English tokens and Chinese n-grams (2-3 chars) without unigram noise."""
    q_lower = query.lower()
    raw_en = re.findall(r"[a-z0-9][a-z0-9_\-]{1,}", q_lower)
    en_terms = list(dict.fromkeys(w for w in raw_en if w not in EN_STOPWORDS and len(w) >= 2))

    # Extract Chinese spans and remove high-frequency stop characters before building bigrams/trigrams
    zh_spans = re.findall(r"[\u4e00-\u9fff]+", q_lower)
    zh_ngrams: List[str] = []
    for span in zh_spans:
        filtered = "".join(ch for ch in span if ch not in ZH_STOPWORDS)
        target = filtered if len(filtered) >= 2 else span
        if len(target) >= 2:
            for i in range(len(target) - 1):
                bg = target[i : i + 2]
                if not all(c in ZH_STOPWORDS for c in bg):
                    zh_ngrams.append(bg)
            for i in range(len(target) - 2):
                zh_ngrams.append(target[i : i + 3])
    zh_ngrams = list(dict.fromkeys(zh_ngrams))
    return en_terms, zh_ngrams


def _compute_noise_multiplier(content: str, chunk_index: int, doc_total_chunks: int) -> float:
    """Down-weight TOC leader-dot pages, tiny fragments, and pure bibliography tails."""
    stripped = content.strip()
    if len(stripped) < 45:
        return 0.20

    # Table of contents leader dots (e.g. "9.1 .........")
    dot_leaders = len(re.findall(r"(?:\.{4,}|…{2,}|·{4,})", stripped))
    if dot_leaders >= 2 or ("目錄" in stripped[:30] and dot_leaders >= 1):
        return 0.25

    # Pure bibliography / reference list tail in longer documents
    lower = stripped.lower()
    if doc_total_chunks >= 10 and chunk_index > int(doc_total_chunks * 0.55):
        citation_markers = len(re.findall(r"(?:\(\d{4}\)|et al\.|doi:|pp\.\s*\d+|\[\d+\])", lower))
        if citation_markers >= 4 and len(stripped) < 900:
            return 0.30

    return 1.0


def _compute_lexical_norm(
    content_lower: str,
    filename_lower: str,
    en_terms: List[str],
    zh_ngrams: List[str],
) -> float:
    """Compute normalized lexical relevance in [0.0, 1.0] without Chinese unigram inflation."""
    total_terms = len(en_terms) + len(zh_ngrams)
    if total_terms == 0:
        return 0.0

    matched_weight = 0.0
    for term in en_terms:
        count = content_lower.count(term)
        if count > 0:
            # BM25-like term frequency saturation
            matched_weight += (count * 1.5) / (count + 0.5)
        elif term in filename_lower:
            matched_weight += 0.6

    for gram in zh_ngrams:
        count = content_lower.count(gram)
        if count > 0:
            matched_weight += (count * 1.4) / (count + 0.5)
        elif gram in filename_lower:
            matched_weight += 0.5

    max_possible = max(1.0, total_terms * 1.2)
    return min(1.0, matched_weight / max_possible)


def _find_references_start_index(ordered_rows: List[Tuple[DocumentChunk, str]]) -> Optional[int]:
    """Detect where the References/Bibliography section starts in a document."""
    total = len(ordered_rows)
    if total < 8:
        return None
    half = total // 2
    for idx, (chunk, _) in enumerate(ordered_rows):
        if idx < half:
            continue
        text_lower = chunk.content.lower()
        if re.search(r"(?:^|\n)\s*(?:\d+\.?\s*)?(?:references|bibliography|參考文獻)\s*(?:\n|$)", text_lower):
            return idx
    return None


class KnowledgeRetriever:
    """
    Hybrid semantic + lexical retriever with noise filtering,
    per-document quota balancing, and academic document skeleton scanning.
    """

    def __init__(self, db: AsyncSession, embedding_service: Optional[GeminiEmbeddingService] = None):
        self.db = db
        self.embedding_service = embedding_service or GeminiEmbeddingService()

    async def _fetch_candidate_rows(
        self,
        document_ids: Optional[List[str]] = None,
    ) -> List[Tuple[DocumentChunk, str]]:
        stmt = (
            select(DocumentChunk, Document.filename)
            .join(Document, DocumentChunk.document_id == Document.id)
        )
        if document_ids:
            stmt = stmt.where(DocumentChunk.document_id.in_(document_ids))
        stmt = stmt.order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
        result = await self.db.execute(stmt)
        return result.all()

    async def _score_rows_for_queries(
        self,
        rows: List[Tuple[DocumentChunk, str]],
        queries: List[str],
        use_semantic: bool = True,
    ) -> Dict[str, Tuple[float, Optional[float]]]:
        """Score every candidate chunk against one or more queries using max fusion score."""
        if not rows or not queries:
            return {}

        doc_counts: Dict[str, int] = {}
        for chunk, _ in rows:
            doc_counts[chunk.document_id] = doc_counts.get(chunk.document_id, 0) + 1

        # Compute query embeddings if semantic retrieval is available
        query_vecs: List[np.ndarray] = []
        if use_semantic and self.embedding_service.is_available():
            for q in queries:
                qv = await self.embedding_service.embed_query(q)
                if qv is not None:
                    query_vecs.append(np.asarray(qv, dtype=np.float32))

        # Pre-parse chunk embeddings matrix for fast cosine similarity
        chunk_vecs: Dict[str, np.ndarray] = {}
        if query_vecs:
            for chunk, _ in rows:
                if chunk.embedding_json:
                    try:
                        vec = np.asarray(json.loads(chunk.embedding_json), dtype=np.float32)
                        if vec.ndim == 1 and vec.size > 0:
                            chunk_vecs[chunk.id] = vec
                    except Exception:
                        pass

        query_features = [_extract_query_features(q) for q in queries]
        best_scores: Dict[str, Tuple[float, Optional[float]]] = {}

        for chunk, filename in rows:
            noise_mult = _compute_noise_multiplier(
                chunk.content, chunk.chunk_index, doc_counts.get(chunk.document_id, 1)
            )
            content_lower = chunk.content.lower()
            filename_lower = filename.lower()

            c_vec = chunk_vecs.get(chunk.id)
            best_total = 0.0
            best_sem: Optional[float] = None

            for q_idx, (en_terms, zh_ngrams) in enumerate(query_features):
                lex_norm = _compute_lexical_norm(content_lower, filename_lower, en_terms, zh_ngrams)
                sem_val: Optional[float] = None
                if c_vec is not None and q_idx < len(query_vecs):
                    qv = query_vecs[q_idx]
                    if qv.shape == c_vec.shape:
                        sem_val = float(np.dot(c_vec, qv))

                if sem_val is not None:
                    sem_pos = max(0.0, sem_val)
                    combined = (0.75 * sem_pos + 0.25 * lex_norm) * noise_mult
                    if best_sem is None or sem_val > best_sem:
                        best_sem = round(sem_val, 4)
                else:
                    combined = lex_norm * noise_mult

                if combined > best_total:
                    best_total = combined

            best_scores[chunk.id] = (round(best_total, 4), best_sem)

        return best_scores

    async def retrieve(
        self,
        query: str,
        document_ids: Optional[List[str]] = None,
        top_k: int = 6,
        use_semantic: bool = True,
    ) -> List[RetrievedChunk]:
        """Retrieve the most relevant chunks using hybrid semantic + lexical scoring."""
        if use_semantic and self.embedding_service.is_available():
            await self.embedding_service.ensure_chunks_embedded(self.db, document_ids)

        rows = await self._fetch_candidate_rows(document_ids)
        if not rows:
            return []

        scores_map = await self._score_rows_for_queries(rows, [query], use_semantic=use_semantic)

        scored_chunks: List[RetrievedChunk] = []
        for chunk, filename in rows:
            score, sem_score = scores_map.get(chunk.id, (0.0, None))
            if score > 0.0:
                scored_chunks.append(
                    RetrievedChunk(
                        chunk_id=chunk.id,
                        document_id=chunk.document_id,
                        filename=filename,
                        page_number=chunk.page_number,
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        score=score,
                        semantic_score=sem_score,
                    )
                )

        scored_chunks.sort(key=lambda x: x.score, reverse=True)

        # Fallback: if no keyword/semantic scores matched (e.g. Mock test), return non-empty first chunks
        if not scored_chunks and rows:
            for chunk, filename in rows[:top_k]:
                scored_chunks.append(
                    RetrievedChunk(
                        chunk_id=chunk.id,
                        document_id=chunk.document_id,
                        filename=filename,
                        page_number=chunk.page_number,
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        score=0.1,
                    )
                )

        return scored_chunks[:top_k]

    async def retrieve_balanced(
        self,
        queries: List[str],
        document_ids: Optional[List[str]] = None,
        per_doc_k: int = 3,
        max_total: int = 20,
        use_semantic: bool = True,
    ) -> List[RetrievedChunk]:
        """
        Retrieve relevant chunks across multiple queries while guaranteeing
        each selected document gets balanced representation before filling remaining slots globally.
        """
        if not queries:
            return []

        if use_semantic and self.embedding_service.is_available():
            await self.embedding_service.ensure_chunks_embedded(self.db, document_ids)

        rows = await self._fetch_candidate_rows(document_ids)
        if not rows:
            return []

        scores_map = await self._score_rows_for_queries(rows, queries, use_semantic=use_semantic)

        by_doc: Dict[str, List[RetrievedChunk]] = {}
        all_candidates: List[RetrievedChunk] = []

        for chunk, filename in rows:
            score, sem_score = scores_map.get(chunk.id, (0.0, None))
            item = RetrievedChunk(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                filename=filename,
                page_number=chunk.page_number,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                score=score,
                semantic_score=sem_score,
            )
            by_doc.setdefault(chunk.document_id, []).append(item)
            all_candidates.append(item)

        selected: List[RetrievedChunk] = []
        seen_ids = set()

        # Pass 1: per-document top quota (so one noisy file cannot starve others)
        for doc_id, doc_items in by_doc.items():
            doc_items.sort(key=lambda x: x.score, reverse=True)
            for item in doc_items[:per_doc_k]:
                if item.score > 0.0 and item.chunk_id not in seen_ids:
                    selected.append(item)
                    seen_ids.add(item.chunk_id)

        # Pass 2: fill remaining budget globally by highest score
        all_candidates.sort(key=lambda x: x.score, reverse=True)
        for item in all_candidates:
            if len(selected) >= max_total:
                break
            if item.score > 0.0 and item.chunk_id not in seen_ids:
                selected.append(item)
                seen_ids.add(item.chunk_id)

        # Fallback if nothing scored > 0
        if not selected:
            for item in all_candidates[:max_total]:
                item.score = 0.1
                selected.append(item)

        selected.sort(key=lambda x: x.score, reverse=True)
        return selected[:max_total]

    async def retrieve_document_skeleton(
        self,
        document_ids: Optional[List[str]] = None,
        head_k: int = 2,
        tail_k: int = 2,
    ) -> List[RetrievedChunk]:
        """
        Fetch structural anchor chunks (Abstract/Introduction at start + Conclusion/Future Work
        before References at end) for each document so whole-paper themes are never missed.
        """
        rows = await self._fetch_candidate_rows(document_ids)
        if not rows:
            return []

        by_doc: Dict[str, List[Tuple[DocumentChunk, str]]] = {}
        for row in rows:
            by_doc.setdefault(row[0].document_id, []).append(row)

        skeletons: List[RetrievedChunk] = []
        seen_ids = set()

        for doc_id, doc_rows in by_doc.items():
            total = len(doc_rows)
            # Head: first substantive non-tiny chunks (title/abstract/intro)
            head_added = 0
            for chunk, filename in doc_rows:
                if _compute_noise_multiplier(chunk.content, chunk.chunk_index, total) >= 0.5:
                    if chunk.id not in seen_ids:
                        skeletons.append(
                            RetrievedChunk(
                                chunk_id=chunk.id,
                                document_id=doc_id,
                                filename=filename,
                                page_number=chunk.page_number,
                                chunk_index=chunk.chunk_index,
                                content=chunk.content,
                                score=0.85,
                                is_skeleton=True,
                            )
                        )
                        seen_ids.add(chunk.id)
                        head_added += 1
                    if head_added >= head_k:
                        break

            # Tail: chunks right before References, prioritizing Conclusion / Future Work sections
            if total > head_k + 2:
                ref_idx = _find_references_start_index(doc_rows)
                end_bound = ref_idx if ref_idx is not None else total
                tail_window = max(tail_k + 4, 6)
                tail_slice = doc_rows[max(head_k, end_bound - tail_window) : end_bound]

                def _is_conclusion_chunk(text: str) -> bool:
                    tl = text.lower()
                    return any(
                        kw in tl
                        for kw in (
                            "conclusion", "future research", "future directions",
                            "future work", "discussion", "總結", "結論", "未來研究", "展望",
                        )
                    )

                prioritized_tail = sorted(
                    reversed(tail_slice),
                    key=lambda row: (1 if _is_conclusion_chunk(row[0].content) else 0),
                    reverse=True,
                )
                tail_added = 0
                for chunk, filename in prioritized_tail:
                    if chunk.id in seen_ids:
                        continue
                    if _compute_noise_multiplier(chunk.content, chunk.chunk_index, total) >= 0.5:
                        skeletons.append(
                            RetrievedChunk(
                                chunk_id=chunk.id,
                                document_id=doc_id,
                                filename=filename,
                                page_number=chunk.page_number,
                                chunk_index=chunk.chunk_index,
                                content=chunk.content,
                                score=0.82,
                                is_skeleton=True,
                            )
                        )
                        seen_ids.add(chunk.id)
                        tail_added += 1
                    if tail_added >= tail_k:
                        break

        return skeletons
