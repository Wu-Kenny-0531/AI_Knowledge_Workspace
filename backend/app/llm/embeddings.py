import asyncio
import json
import os
import time
from typing import List, Optional
import httpx
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import DocumentChunk

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIM = 768
EMBEDDING_BATCH_SIZE = 50
TRANSIENT_5XX_CODES = {500, 502, 503, 504}


def l2_normalize(vec: List[float]) -> List[float]:
    """L2-normalize a single embedding vector so inner product equals cosine similarity."""
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm <= 0.0 or not np.isfinite(norm):
        return vec
    return (arr / norm).tolist()


class RateLimitHitError(Exception):
    """Internal signal to trip the embedding cooldown circuit breaker on HTTP 429."""


class GeminiEmbeddingService:
    """Async Gemini embedding client with batching, 429 cooldown circuit breaker, and SQLite caching."""

    # Shared process-wide cooldown timestamp when free-tier RPM/TPM quota is hit
    _cooldown_until: float = 0.0

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or getattr(settings, "GEMINI_API_KEY", "")
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    def is_available(self) -> bool:
        if not (self.api_key and len(self.api_key.strip()) > 5):
            return False
        if time.monotonic() < GeminiEmbeddingService._cooldown_until:
            return False
        return True

    @classmethod
    def _trip_cooldown(cls, seconds: float = 65.0) -> None:
        cls._cooldown_until = max(cls._cooldown_until, time.monotonic() + seconds)

    async def _post_batch(
        self,
        client: httpx.AsyncClient,
        requests_payload: List[dict],
        max_retries: int = 1,
    ) -> Optional[List[List[float]]]:
        url = f"{self.base_url}/models/{EMBEDDING_MODEL}:batchEmbedContents?key={self.api_key}"
        for attempt in range(max_retries + 1):
            try:
                resp = await client.post(url, json={"requests": requests_payload})
                if resp.status_code == 200:
                    data = resp.json()
                    embeddings = data.get("embeddings", [])
                    return [l2_normalize(item.get("values", [])) for item in embeddings]
                if resp.status_code == 429:
                    print(
                        "[GeminiEmbedding] Hit HTTP 429 quota limit; entering 65s cooldown and falling back to lexical retrieval.",
                        flush=True,
                    )
                    self._trip_cooldown(65.0)
                    raise RateLimitHitError()
                if resp.status_code in TRANSIENT_5XX_CODES and attempt < max_retries:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                print(
                    f"[GeminiEmbedding] batchEmbedContents failed ({resp.status_code}): {resp.text[:200]}",
                    flush=True,
                )
                return None
            except RateLimitHitError:
                raise
            except httpx.RequestError as e:
                if attempt < max_retries:
                    await asyncio.sleep(1.0)
                    continue
                print(f"[GeminiEmbedding] Network error: {e}", flush=True)
                return None
        return None

    async def embed_texts(
        self,
        texts: List[str],
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> List[Optional[List[float]]]:
        """Compute L2-normalized 768-dim embeddings for a list of texts."""
        if not texts or not self.is_available():
            return [None] * len(texts)

        results: List[Optional[List[float]]] = [None] * len(texts)
        async with httpx.AsyncClient(timeout=45.0) as client:
            for start in range(0, len(texts), EMBEDDING_BATCH_SIZE):
                if not self.is_available():
                    break
                batch_texts = texts[start : start + EMBEDDING_BATCH_SIZE]
                reqs = [
                    {
                        "model": f"models/{EMBEDDING_MODEL}",
                        "taskType": task_type,
                        "outputDimensionality": EMBEDDING_DIM,
                        "content": {"parts": [{"text": (t or " ")[:8000]}]},
                    }
                    for t in batch_texts
                ]
                try:
                    vecs = await self._post_batch(client, reqs)
                except RateLimitHitError:
                    break
                if vecs and len(vecs) == len(batch_texts):
                    for offset, vec in enumerate(vecs):
                        if vec and len(vec) == EMBEDDING_DIM:
                            results[start + offset] = vec
        return results

    async def embed_query(self, query: str) -> Optional[List[float]]:
        """Compute a normalized query embedding for retrieval."""
        if not query or not query.strip() or not self.is_available():
            return None
        vecs = await self.embed_texts([query.strip()], task_type="RETRIEVAL_QUERY")
        return vecs[0] if vecs else None

    async def ensure_chunks_embedded(
        self,
        session: AsyncSession,
        document_ids: Optional[List[str]] = None,
        max_chunks_per_call: int = 150,
    ) -> int:
        """
        Lazily backfill embeddings for DocumentChunk rows where embedding_json is NULL,
        capped per call to respect free-tier RPM limits and stopping immediately on 429.
        """
        if not self.is_available():
            return 0

        stmt = select(DocumentChunk).where(DocumentChunk.embedding_json.is_(None))
        if document_ids:
            stmt = stmt.where(DocumentChunk.document_id.in_(document_ids))
        # Order by chunk_index first so head/abstract/body of every doc gets embedded before bibliography tails
        stmt = stmt.order_by(DocumentChunk.chunk_index, DocumentChunk.document_id)
        if max_chunks_per_call > 0:
            stmt = stmt.limit(max_chunks_per_call)

        res = await session.execute(stmt)
        missing_chunks = res.scalars().all()
        if not missing_chunks:
            return 0

        print(
            f"[GeminiEmbedding] Backfilling embeddings for {len(missing_chunks)} chunks...",
            flush=True,
        )
        embedded_count = 0
        for start in range(0, len(missing_chunks), EMBEDDING_BATCH_SIZE):
            if not self.is_available():
                break
            batch = missing_chunks[start : start + EMBEDDING_BATCH_SIZE]
            vecs = await self.embed_texts(
                [c.content for c in batch],
                task_type="RETRIEVAL_DOCUMENT",
            )
            updated_in_batch = 0
            for chunk_obj, vec in zip(batch, vecs):
                if vec is not None:
                    chunk_obj.embedding_json = json.dumps(vec)
                    embedded_count += 1
                    updated_in_batch += 1
            if updated_in_batch > 0:
                await session.commit()

        print(f"[GeminiEmbedding] Backfilled {embedded_count} chunks.", flush=True)
        return embedded_count
