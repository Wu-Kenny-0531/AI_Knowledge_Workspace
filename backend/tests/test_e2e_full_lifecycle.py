import asyncio
import os
import fitz
from httpx import AsyncClient, ASGITransport

from main import app
from app.db.init_db import init_database

async def run_full_e2e_lifecycle():
    print("=======================================================")
    print("Starting AI Knowledge Workspace End-to-End System Test")
    print("=======================================================")

    await init_database()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Step 1: Health Check
        health_res = await client.get("/api/health")
        assert health_res.status_code == 200
        assert health_res.json()["status"] == "healthy"
        print("✓ [E2E Step 1] Backend Health Check PASSED")

        # Step 2: Prepare and upload two test documents
        pdf_file = "e2e_paper_alpha.pdf"
        txt_file = "e2e_notes_beta.txt"

        # Create 2-page PDF
        pdf_doc = fitz.open()
        p1 = pdf_doc.new_page()
        p1.insert_text((50, 60), "Autonomous AI Agents in Research: Multi-document Synthesis Architecture.", fontsize=12)
        p1.insert_text((50, 100), "Grounded reasoning requires strictly preserving page numbers during chunking.", fontsize=10)
        p2 = pdf_doc.new_page()
        p2.insert_text((50, 60), "Empirical Study on Local Models vs Frontier Cloud APIs.", fontsize=12)
        p2.insert_text((50, 100), "Contradiction found: Local models maximize privacy but struggle with complex tool chains.", fontsize=10)
        pdf_doc.save(pdf_file)
        pdf_doc.close()

        # Create TXT
        with open(txt_file, "w", encoding="utf-8") as f:
            f.write(
                "Knowledge Base Best Practices:\n"
                "To prevent prompt injection, untrusted document content must be isolated inside XML tags.\n"
                "Human-in-the-loop review ensures that synthesized reports are verified prior to archival."
            )

        try:
            with open(pdf_file, "rb") as f1, open(txt_file, "rb") as f2:
                upload_res = await client.post(
                    "/api/v1/documents/upload",
                    files=[
                        ("files", (pdf_file, f1, "application/pdf")),
                        ("files", (txt_file, f2, "text/plain"))
                    ]
                )
            assert upload_res.status_code == 200, upload_res.text
            uploaded_docs = upload_res.json()["documents"]
            assert len(uploaded_docs) == 2
            pdf_id = uploaded_docs[0]["id"]
            txt_id = uploaded_docs[1]["id"]
            print(f"✓ [E2E Step 2] Documents Upload & Auto-Parsing PASSED (PDF ID: {pdf_id[:8]}, TXT ID: {txt_id[:8]})")

            # Step 3: Verify Chunks and Page Numbers
            chunks_res = await client.get(f"/api/v1/documents/{pdf_id}/chunks")
            assert chunks_res.status_code == 200
            pdf_chunks = chunks_res.json()
            assert len(pdf_chunks) >= 2
            assert any(c["page_number"] == 1 for c in pdf_chunks)
            assert any(c["page_number"] == 2 for c in pdf_chunks)
            print(f"✓ [E2E Step 3] Chunking & Page Grounding PASSED ({len(pdf_chunks)} chunks with exact page numbers)")

            # Step 4: Launch LangGraph Agent Research Task
            task_payload = {
                "topic": "Autonomous Grounded Knowledge Synthesis and Model Selection",
                "research_questions": [
                    "How does grounded reasoning preserve citations across multi-page documents?",
                    "What is the contradiction between local models and frontier APIs?"
                ],
                "document_ids": [pdf_id, txt_id],
                "output_depth": "comprehensive"
            }
            start_res = await client.post("/api/v1/tasks/start", json=task_payload)
            assert start_res.status_code == 200, start_res.text
            task_id = start_res.json()["task_id"]
            print(f"✓ [E2E Step 4] Research Task Launched (Task ID: {task_id})")

            # Step 5: Wait for Agent Execution to Complete
            # Poll task status until AWAITING_REVIEW
            max_wait = 30
            completed = False
            for _ in range(max_wait):
                await asyncio.sleep(1)
                t_detail_res = await client.get(f"/api/v1/tasks/{task_id}")
                if t_detail_res.status_code == 200:
                    status = t_detail_res.json()["status"]
                    if status == "AWAITING_REVIEW":
                        completed = True
                        break
                    elif status == "FAILED":
                        raise RuntimeError("Task execution failed.")

            assert completed, "Task should complete within timeout."
            print("✓ [E2E Step 5] LangGraph Agent Execution State Machine Completed (Status: AWAITING_REVIEW)")

            # Step 6: Fetch Generated Result and Verify Strict Citations
            result_res = await client.get(f"/api/v1/results/{task_id}")
            assert result_res.status_code == 200, result_res.text
            result_data = result_res.json()
            assert result_data["review_status"] == "DRAFT"
            assert len(result_data["citations"]) > 0
            print(f"✓ [E2E Step 6] Research Result Retrieved ({len(result_data['citations'])} citations verified)")

            for cite in result_data["citations"]:
                print(f"   Citation [{cite['citation_index']}]: Page {cite['page_number']} | Confidence: {int(cite['confidence_score'] * 100)}% | Verified: {cite['is_verified']}")
                assert cite["is_verified"] is True
                assert cite["confidence_score"] >= 0.80

            # Step 7: Human-in-the-Loop Confirmation
            result_id = result_data["id"]
            confirm_res = await client.post(f"/api/v1/results/{result_id}/confirm")
            assert confirm_res.status_code == 200
            assert confirm_res.json()["review_status"] == "CONFIRMED"
            print("✓ [E2E Step 7] Human-in-the-Loop Review Confirmation PASSED (Status: CONFIRMED)")

            # Step 8: Clean up test documents
            await client.delete(f"/api/v1/documents/{pdf_id}")
            await client.delete(f"/api/v1/documents/{txt_id}")
            print("✓ [E2E Step 8] Test Documents Cleanup PASSED")

        finally:
            if os.path.exists(pdf_file):
                os.remove(pdf_file)
            if os.path.exists(txt_file):
                os.remove(txt_file)

    print("=======================================================")
    print("ALL END-TO-END ACCEPTANCE TESTS PASSED SUCCESSFULLY! 🚀")
    print("=======================================================")

if __name__ == "__main__":
    asyncio.run(run_full_e2e_lifecycle())
