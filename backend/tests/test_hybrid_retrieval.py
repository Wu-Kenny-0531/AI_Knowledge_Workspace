import asyncio
import json
import uuid
from unittest.mock import AsyncMock

from app.db.init_db import init_database
from app.db.models import Document, DocumentChunk
from app.db.session import AsyncSessionLocal
from app.llm.mock_adapter import MockLLMClient
from app.tools.extractor import ExtractedPoint, InformationExtractor
from app.tools.retriever import KnowledgeRetriever, RetrievedChunk


async def run_hybrid_retrieval_tests():
    await init_database()

    # 1. Test lexical scoring without Chinese unigram inflation + TOC penalty
    en_doc_id = f"test-en-{uuid.uuid4().hex[:8]}"
    zh_doc_id = f"test-zh-{uuid.uuid4().hex[:8]}"

    async with AsyncSessionLocal() as session:
        en_doc = Document(
            id=en_doc_id,
            filename="Sun et al. (2024) Alternative data in finance.pdf",
            file_type="pdf",
            file_size=1000,
            file_hash=uuid.uuid4().hex,
            storage_path="test_en.pdf",
            parse_status="COMPLETED",
        )
        zh_doc = Document(
            id=zh_doc_id,
            filename="07讓AI看懂你的世界.pdf",
            file_type="pdf",
            file_size=1000,
            file_hash=uuid.uuid4().hex,
            storage_path="test_zh.pdf",
            parse_status="COMPLETED",
        )
        session.add_all([en_doc, zh_doc])
        await session.flush()

        # Simulate:
        # - noisy Chinese chunk with common chars ('的','在','中','資','料')
        # - TOC leader-dot chunk
        # - real English paper head, body, conclusion, and References tail
        chunks = [
            DocumentChunk(
                id=f"c-zh-noise-{uuid.uuid4().hex[:6]}",
                document_id=zh_doc_id,
                chunk_index=0,
                page_number=13,
                content="在這個世界中的資料整理與AI應用工作流程教學，包含如何設定資料夾與日常管理。",
                embedding_json=json.dumps([0.2, 0.9, 0.0]),
            ),
            DocumentChunk(
                id=f"c-en-toc-{uuid.uuid4().hex[:6]}",
                document_id=en_doc_id,
                chunk_index=0,
                page_number=1,
                content="目錄 Table of Contents\n1. Introduction ......... 1\n2. Alternative Data ......... 5\n3. Conclusion ......... 20",
                embedding_json=json.dumps([0.6, 0.8, 0.0]),
            ),
            DocumentChunk(
                id=f"c-en-abstract-{uuid.uuid4().hex[:6]}",
                document_id=en_doc_id,
                chunk_index=1,
                page_number=1,
                content="Abstract: This survey reviews recent progress in alternative data for finance and business, categorizing satellite imagery, web traffic, and ESG datasets.",
                embedding_json=json.dumps([0.95, 0.3, 0.0]),
            ),
            DocumentChunk(
                id=f"c-en-body-{uuid.uuid4().hex[:6]}",
                document_id=en_doc_id,
                chunk_index=4,
                page_number=8,
                content="Alternative data enables alpha generation beyond traditional financial statements, though data quality and privacy regulation remain key challenges.",
                embedding_json=json.dumps([0.92, 0.35, 0.0]),
            ),
            DocumentChunk(
                id=f"c-en-conc-{uuid.uuid4().hex[:6]}",
                document_id=en_doc_id,
                chunk_index=6,
                page_number=18,
                content="Conclusion and Future Research Directions: Future studies should explore LLM-driven multimodal fusion and standardized compliance auditing for alternative data.",
                embedding_json=json.dumps([0.90, 0.4, 0.0]),
            ),
            DocumentChunk(
                id=f"c-en-refs-{uuid.uuid4().hex[:6]}",
                document_id=en_doc_id,
                chunk_index=8,
                page_number=21,
                content="References\n[1] Smith et al. (2020) Alternative data, pp. 10-20, doi:10.1000/xyz\n[2] Lee et al. (2021) Finance data, pp. 30-45, doi:10.1000/abc\n[3] Wu (2022) Data, pp. 1-9\n[4] Chen (2023) Survey, pp. 11-19",
                embedding_json=json.dumps([0.4, 0.5, 0.0]),
            ),
        ]
        # Add filler chunks so total >= 10 for references boundary detection
        for idx in [2, 3, 5, 7, 9]:
            chunks.append(
                DocumentChunk(
                    id=f"c-en-fill-{idx}-{uuid.uuid4().hex[:4]}",
                    document_id=en_doc_id,
                    chunk_index=idx,
                    page_number=idx + 1,
                    content=f"Section {idx} discusses empirical methodology and market microstructure evaluations in detail.",
                    embedding_json=json.dumps([0.3, 0.5, 0.0]),
                )
            )

        session.add_all(chunks)
        await session.commit()

        try:
            retriever = KnowledgeRetriever(session)
            # Mock embedding query to return [1.0, 0.0, 0.0] (matching English alternative data chunks)
            retriever.embedding_service.is_available = lambda: True
            retriever.embedding_service.ensure_chunks_embedded = AsyncMock(return_value=0)
            retriever.embedding_service.embed_query = AsyncMock(return_value=[1.0, 0.0, 0.0])

            results = await retriever.retrieve(
                query="另類資料的進展與未來研究方向",
                document_ids=[en_doc_id, zh_doc_id],
                top_k=4,
            )
            assert len(results) == 4
            assert results[0].document_id == en_doc_id, f"Expected English paper #1, got {results[0].filename}"
            assert "Abstract:" in results[0].content or "Alternative data" in results[0].content
            assert "Table of Contents" not in results[0].content
            print(f"✓ Test 1 (Hybrid cross-lingual retrieval + TOC penalty) PASSED! Top1={results[0].filename} score={results[0].score}")

            # 2. Test per-document balanced quota
            balanced = await retriever.retrieve_balanced(
                queries=["另類資料的進展", "alternative data future directions"],
                document_ids=[en_doc_id, zh_doc_id],
                per_doc_k=1,
                max_total=5,
            )
            doc_ids_in_balanced = {r.document_id for r in balanced}
            assert en_doc_id in doc_ids_in_balanced and zh_doc_id in doc_ids_in_balanced
            print("✓ Test 2 (Per-document balanced quota) PASSED!")

            # 3. Test document skeleton skips TOC at start and skips References at end
            skeletons = await retriever.retrieve_document_skeleton(
                document_ids=[en_doc_id],
                head_k=1,
                tail_k=1,
            )
            skeleton_texts = [s.content for s in skeletons]
            assert any("Abstract:" in t for t in skeleton_texts), f"Skeleton missed Abstract: {skeleton_texts}"
            assert any("Conclusion and Future Research" in t for t in skeleton_texts), f"Skeleton missed Conclusion: {skeleton_texts}"
            assert not any(t.startswith("References") for t in skeleton_texts), "Skeleton should skip References!"
            print("✓ Test 3 (Skeleton scan grabs Abstract & Conclusion while skipping TOC & References) PASSED!")

            # 4. Test InformationExtractor chunk reconciliation
            sample_chunk = RetrievedChunk(
                chunk_id="real-chunk-uuid-123",
                document_id=en_doc_id,
                filename="Sun et al. (2024)",
                page_number=18,
                chunk_index=6,
                content="Future studies should explore LLM-driven multimodal fusion for alternative data.",
                score=0.9,
            )
            bad_point = ExtractedPoint(
                claim="未來研究建議探索 LLM 多模態融合",
                quoted_snippet="Future studies should explore LLM-driven multimodal fusion",
                page_number=None,
                chunk_id="wrong-id",
                filename="wrong.pdf",
            )
            reconciled = InformationExtractor._reconcile_findings([bad_point], [sample_chunk])
            assert len(reconciled) == 1
            assert reconciled[0].chunk_id == "real-chunk-uuid-123"
            assert reconciled[0].page_number == 18
            assert reconciled[0].filename == "Sun et al. (2024)"
            print("✓ Test 4 (InformationExtractor finding reconciliation) PASSED!")

            # 5. MockLLMClient compatibility check
            mock_extractor = InformationExtractor(MockLLMClient())
            mock_res = await mock_extractor.extract_for_question("Test?", [sample_chunk])
            assert len(mock_res.findings) == 1
            assert mock_res.findings[0].chunk_id == "real-chunk-uuid-123"
            print("✓ Test 5 (MockLLMClient compatibility with upgraded extractor) PASSED!")

        finally:
            await session.delete(en_doc)
            await session.delete(zh_doc)
            await session.commit()


if __name__ == "__main__":
    asyncio.run(run_hybrid_retrieval_tests())
    print("All Hybrid Retrieval & Skeleton Tests PASSED!")
