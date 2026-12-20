import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
import httpx
from pydantic import BaseModel

from app.llm.base import LLMAuthenticationError, LLMError, LLMRateLimitError
from app.llm.gemini_adapter import GeminiClient


class DummySchema(BaseModel):
    answer: str


def make_response(status_code: int, json_data=None, text: str = ""):
    return SimpleNamespace(
        status_code=status_code,
        text=text or (str(json_data) if json_data is not None else ""),
        json=lambda: json_data,
    )


async def run_tests():
    # 1. Retry succeeds on second attempt of primary model after 503
    client = GeminiClient(api_key="test-key", model_name="gemini-3.5-flash-lite")
    responses = [
        make_response(503, text="UNAVAILABLE"),
        make_response(200, {"candidates": [{"content": {"parts": [{"text": "ok-after-retry"}]}}]}),
    ]
    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=responses)) as mock_post, \
         patch("asyncio.sleep", new=AsyncMock()):
        res = await client.generate("hello")
        assert res == "ok-after-retry"
        assert mock_post.call_count == 2
        assert "gemini-3.5-flash-lite" in mock_post.call_args_list[0].args[0]
        assert "gemini-3.5-flash-lite" in mock_post.call_args_list[1].args[0]
    print("✓ Test 1 (503 retry succeeds on primary model) PASSED")

    # 2. Primary model stays 503 -> falls back to next candidate model
    client = GeminiClient(api_key="test-key", model_name="gemini-3.1-flash-lite")
    responses = [
        make_response(503, text="UNAVAILABLE"),
        make_response(503, text="UNAVAILABLE"),
        make_response(200, {"candidates": [{"content": {"parts": [{"text": "ok-from-fallback"}]}}]}),
    ]
    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=responses)) as mock_post, \
         patch("asyncio.sleep", new=AsyncMock()):
        res = await client.generate("hello")
        assert res == "ok-from-fallback"
        assert mock_post.call_count == 3
        assert "gemini-3.1-flash-lite" in mock_post.call_args_list[0].args[0]
        assert "gemini-3.1-flash-lite" in mock_post.call_args_list[1].args[0]
        assert "gemini-3.5-flash-lite" in mock_post.call_args_list[2].args[0]
    print("✓ Test 2 (503 fallback to secondary model) PASSED")

    # 3. 404 skips immediately without extra retry
    client = GeminiClient(api_key="test-key", model_name="custom-missing-model")
    responses = [
        make_response(404, text="NOT_FOUND"),
        make_response(200, {"candidates": [{"content": {"parts": [{"text": "ok-after-404"}]}}]}),
    ]
    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=responses)) as mock_post, \
         patch("asyncio.sleep", new=AsyncMock()) as mock_sleep:
        res = await client.generate("hello")
        assert res == "ok-after-404"
        assert mock_post.call_count == 2
        assert mock_sleep.call_count == 0
    print("✓ Test 3 (404 immediate fallback without sleep) PASSED")

    # 4. All models return 503 -> clear Chinese error message
    client = GeminiClient(api_key="test-key", model_name="gemini-3.5-flash-lite")
    responses = [make_response(503, text="UNAVAILABLE") for _ in range(6)]
    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=responses)), \
         patch("asyncio.sleep", new=AsyncMock()):
        try:
            await client.generate("hello")
            assert False, "Expected LLMError on all 503"
        except LLMError as e:
            assert "503 UNAVAILABLE" in str(e)
            assert "備援模型" in str(e)
    print("✓ Test 4 (All 503 raises descriptive LLMError) PASSED")

    # 5. Auth error 403 fails fast without fallback
    client = GeminiClient(api_key="bad-key", model_name="gemini-3.5-flash-lite")
    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=make_response(403, text="FORBIDDEN"))) as mock_post:
        try:
            await client.generate("hello")
            assert False, "Expected LLMAuthenticationError"
        except LLMAuthenticationError:
            assert mock_post.call_count == 1
    print("✓ Test 5 (403 fails fast with LLMAuthenticationError) PASSED")

    # 6. generate_structured handles RequestError + 503 fallback cleanly
    client = GeminiClient(api_key="test-key", model_name="gemini-3.5-flash-lite")
    responses = [
        httpx.ConnectError("temporary network issue"),
        make_response(503, text="UNAVAILABLE"),
        make_response(200, {"candidates": [{"content": {"parts": [{"text": '{"answer": "verified"}'}]}}]}),
    ]
    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=responses)), \
         patch("asyncio.sleep", new=AsyncMock()):
        res = await client.generate_structured("hello", DummySchema)
        assert res.answer == "verified"
    print("✓ Test 6 (generate_structured RequestError + 503 fallback) PASSED")

    # 7. Rate limit across all models raises LLMRateLimitError
    client = GeminiClient(api_key="test-key", model_name="gemini-3.5-flash-lite")
    responses = [make_response(429, text="RESOURCE_EXHAUSTED") for _ in range(6)]
    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=responses)), \
         patch("asyncio.sleep", new=AsyncMock()):
        try:
            await client.generate("hello")
            assert False, "Expected LLMRateLimitError"
        except LLMRateLimitError:
            pass
    print("✓ Test 7 (All 429 raises LLMRateLimitError) PASSED")

    # 8. Trailing comma JSON gets repaired cleanly
    client = GeminiClient(api_key="test-key", model_name="gemini-3.5-flash-lite")
    trailing_json = '{"answer": "repaired",}'
    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=make_response(200, {"candidates": [{"content": {"parts": [{"text": trailing_json}]}}]}))):
        res = await client.generate_structured("hello", DummySchema)
        assert res.answer == "repaired"
    print("✓ Test 8 (Trailing comma JSON repair) PASSED")

    # 9. Malformed JSON on first attempt retries and succeeds on second attempt
    client = GeminiClient(api_key="test-key", model_name="gemini-3.5-flash-lite")
    responses = [
        make_response(200, {"candidates": [{"content": {"parts": [{"text": '{"answer": broken'}]}}]}),
        make_response(200, {"candidates": [{"content": {"parts": [{"text": '{"answer": "recovered"}'}]}}]}),
    ]
    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=responses)) as mock_post:
        res = await client.generate_structured("hello", DummySchema)
        assert res.answer == "recovered"
        assert mock_post.call_count == 2
    print("✓ Test 9 (Malformed JSON auto-retry succeeds) PASSED")


if __name__ == "__main__":
    asyncio.run(run_tests())
    print("All Gemini Retry & Fallback Tests PASSED!")
