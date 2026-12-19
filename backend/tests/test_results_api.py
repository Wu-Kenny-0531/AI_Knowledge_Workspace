import asyncio
from app.db.init_db import init_database
from app.db.session import AsyncSessionLocal
from app.tools.citation_checker import CitationChecker

async def run_results_tests():
    await init_database()

    # 1. Test CitationChecker matching algorithm
    original_chunk = (
        "3. Comparative Findings and Contradiction Analysis\n"
        "Our experiments reveal a significant contradiction between local and cloud-based models.\n"
        "While local models provide optimal privacy, their tool-calling accuracy degrades."
    )
    quote_exact = "contradiction between local and cloud-based models"
    quote_partial = "local models provide optimal privacy"
    quote_fake = "This sentence was hallucinated and never appeared in the text."

    ratio_exact = CitationChecker.calculate_match_ratio(quote_exact, original_chunk)
    ratio_partial = CitationChecker.calculate_match_ratio(quote_partial, original_chunk)
    ratio_fake = CitationChecker.calculate_match_ratio(quote_fake, original_chunk)

    assert ratio_exact == 1.0, f"Exact quote must match 1.0, got {ratio_exact}"
    assert ratio_partial == 1.0, f"Substring quote must match 1.0, got {ratio_partial}"
    assert ratio_fake < 0.3, f"Fake quote ratio should be low, got {ratio_fake}"
    print("✓ CitationChecker string verification algorithm test PASSED!")

    # 2. Test Results API endpoints
    from httpx import AsyncClient, ASGITransport
    from main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/results/latest")
        assert res.status_code == 200, res.text
        data = res.json()
        assert "id" in data
        assert len(data["citations"]) > 0
        result_id = data["id"]
        print(f"✓ GET /api/v1/results/latest PASSED! Got report with {len(data['citations'])} citations.")

        # Test Editing Result
        update_res = await client.put(
            f"/api/v1/results/{result_id}",
            json={"full_markdown_report": "# Updated Report\nThis was updated by user review."}
        )
        assert update_res.status_code == 200
        assert "Updated Report" in update_res.json()["full_markdown_report"]
        print("✓ PUT /api/v1/results/{id} update PASSED!")

        # Test Confirming Result
        confirm_res = await client.post(f"/api/v1/results/{result_id}/confirm")
        assert confirm_res.status_code == 200
        assert confirm_res.json()["review_status"] == "CONFIRMED"
        print("✓ POST /api/v1/results/{id}/confirm Human-in-the-Loop confirmation PASSED!")

    print("All Phase 6 Results & Strict Citation Tests PASSED!")

if __name__ == "__main__":
    asyncio.run(run_results_tests())
