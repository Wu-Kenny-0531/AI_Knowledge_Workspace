import os
import asyncio
from httpx import AsyncClient, ASGITransport
import fitz

from main import app
from app.db.init_db import init_database

async def run_document_api_tests():
    await init_database()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health check
        res = await client.get("/api/health")
        assert res.status_code == 200

        # 2. Create sample PDF
        test_pdf = "api_test.pdf"
        doc = fitz.open()
        p1 = doc.new_page()
        p1.insert_text((50, 50), "Testing AI Knowledge Workspace document upload pipeline.")
        doc.save(test_pdf)
        doc.close()

        try:
            with open(test_pdf, "rb") as f:
                upload_res = await client.post(
                    "/api/v1/documents/upload",
                    files={"files": (test_pdf, f, "application/pdf")}
                )
            assert upload_res.status_code == 200, upload_res.text
            data = upload_res.json()
            assert len(data["documents"]) == 1
            doc_id = data["documents"][0]["id"]
            assert data["documents"][0]["parse_status"] == "COMPLETED"
            assert data["documents"][0]["chunk_count"] >= 1
            print(f"✓ Upload test PASSED! doc_id={doc_id}, chunks={data['documents'][0]['chunk_count']}")

            # 3. List documents
            list_res = await client.get("/api/v1/documents")
            assert list_res.status_code == 200
            docs = list_res.json()
            assert any(d["id"] == doc_id for d in docs)
            print("✓ List documents test PASSED!")

            # 4. Get chunks
            chunks_res = await client.get(f"/api/v1/documents/{doc_id}/chunks")
            assert chunks_res.status_code == 200
            chunks = chunks_res.json()
            assert len(chunks) >= 1
            assert chunks[0]["page_number"] == 1
            print("✓ Get chunks test PASSED!")

            # 5. Delete document
            del_res = await client.delete(f"/api/v1/documents/{doc_id}")
            assert del_res.status_code == 200
            print("✓ Delete document test PASSED!")

        finally:
            if os.path.exists(test_pdf):
                os.remove(test_pdf)

if __name__ == "__main__":
    asyncio.run(run_document_api_tests())
    print("All Document API End-to-End Tests PASSED!")
