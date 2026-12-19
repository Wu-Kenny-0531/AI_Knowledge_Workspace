import asyncio
from app.db.init_db import init_database
from app.db.session import AsyncSessionLocal
from app.tools.retriever import KnowledgeRetriever
from app.tools.summarizer import DocumentSummarizer
from app.tools.extractor import InformationExtractor
from app.llm.mock_adapter import MockLLMClient

async def run_tool_tests():
    await init_database()

    async with AsyncSessionLocal() as session:
        # 1. Test KnowledgeRetriever
        retriever = KnowledgeRetriever(session)
        chunks = await retriever.retrieve("contradiction local cloud", top_k=3)
        assert len(chunks) > 0, "Retriever should return relevant chunks."
        print(f"✓ KnowledgeRetriever test PASSED! Retrieved {len(chunks)} chunks.")
        assert any(c.page_number == 2 for c in chunks), "Should retrieve Page 2 containing contradiction findings."
        print(f"  Top chunk: Page {chunks[0].page_number}, Score {chunks[0].score}: {chunks[0].content[:60]}...")

        # 2. Test DocumentSummarizer
        mock_llm = MockLLMClient()
        summarizer = DocumentSummarizer(mock_llm)
        dummy_chunks = [
            {"page_number": c.page_number, "content": c.content}
            for c in chunks
        ]
        summary = await summarizer.summarize_chunks("test_doc.pdf", dummy_chunks)
        assert summary.executive_summary is not None
        assert len(summary.key_findings) > 0
        print(f"✓ DocumentSummarizer test PASSED! Executive summary generated.")

        # 3. Test InformationExtractor
        extractor = InformationExtractor(mock_llm)
        extracted = await extractor.extract_for_question(
            "What is the contradiction between local models and cloud models?",
            chunks
        )
        assert len(extracted.findings) > 0
        print(f"✓ InformationExtractor test PASSED! Extracted {len(extracted.findings)} factual findings with citations.")

if __name__ == "__main__":
    asyncio.run(run_tool_tests())
    print("All Phase 4 Analysis Tool Tests PASSED!")
