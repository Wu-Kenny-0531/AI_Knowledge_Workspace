import asyncio
from httpx import AsyncClient, ASGITransport
from main import app

async def test_static():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Check API
        api_res = await client.get("/api/health")
        assert api_res.status_code == 200
        print("✓ /api/health returned 200")

        # Check Static Frontend
        html_res = await client.get("/")
        assert html_res.status_code == 200
        assert "<title>" in html_res.text or "<div id=\"root\">" in html_res.text
        print("✓ Frontend root (/) successfully served from dist/index.html")

if __name__ == "__main__":
    asyncio.run(test_static())
    print("Static & API Unified Server PASSED!")
