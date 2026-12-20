import asyncio
import json
import os
import random
import re
from typing import Any, Dict, List, Optional, Type
import httpx
from app.llm.base import BaseLLMClient, LLMError, LLMAuthenticationError, LLMRateLimitError, T
from app.core.security import SYSTEM_SECURITY_PREAMBLE

DEPRECATED_GEMINI_MODELS = {
    "gemini-1.5-flash",
    "gemini-1.5-pro",
    "gemini-2.0-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
}
FALLBACK_GEMINI_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
)
TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}


class GeminiClient(BaseLLMClient):
    """Async client for Google Gemini API with automatic retry and model fallback."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: str = "gemini-3.5-flash-lite",
    ):
        from app.core.config import settings
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or getattr(settings, "GEMINI_API_KEY", "")
        # Automatically upgrade deprecated models to gemini-3.5-flash-lite
        if model_name in DEPRECATED_GEMINI_MODELS:
            self.model_name = "gemini-3.5-flash-lite"
        else:
            self.model_name = model_name
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    def _get_candidate_models(self) -> List[str]:
        candidates = [self.model_name]
        for fb in FALLBACK_GEMINI_MODELS:
            if fb not in candidates:
                candidates.append(fb)
        return candidates

    async def _request_with_retry_and_fallback(
        self,
        payload: Dict[str, Any],
        max_retries_per_model: int = 1,
    ) -> str:
        """Send generateContent request with transient retry and automatic model fallback."""
        candidate_models = self._get_candidate_models()
        last_error: Optional[Exception] = None
        last_status_code: Optional[int] = None

        async with httpx.AsyncClient(timeout=90.0) as client:
            for model in candidate_models:
                url = f"{self.base_url}/models/{model}:generateContent?key={self.api_key}"

                for attempt in range(max_retries_per_model + 1):
                    try:
                        resp = await client.post(url, json=payload)
                    except httpx.RequestError as e:
                        last_error = LLMError(f"連線至 Gemini API 失敗: {str(e)}")
                        if attempt < max_retries_per_model:
                            await asyncio.sleep(1.2 + random.uniform(0.0, 0.5))
                            continue
                        break

                    if resp.status_code in (400, 401, 403):
                        raise LLMAuthenticationError(
                            f"Gemini API 驗證錯誤 (請確認 API 金鑰有效): {resp.text}"
                        )

                    if resp.status_code == 404:
                        last_status_code = 404
                        last_error = LLMError(f"Gemini 模型 {model} 不可用 (404): {resp.text}")
                        break  # Immediately move to next fallback model

                    if resp.status_code in TRANSIENT_STATUS_CODES:
                        last_status_code = resp.status_code
                        if resp.status_code == 429:
                            last_error = LLMRateLimitError(f"Gemini API 超過使用額度 (429): {resp.text}")
                        else:
                            last_error = LLMError(f"Gemini API 錯誤 ({resp.status_code}): {resp.text}")

                        print(
                            f"[GeminiClient] Model {model} returned HTTP {resp.status_code} "
                            f"(attempt {attempt + 1}/{max_retries_per_model + 1})",
                            flush=True,
                        )
                        if attempt < max_retries_per_model:
                            await asyncio.sleep(1.5 * (attempt + 1) + random.uniform(0.0, 0.5))
                            continue
                        break  # Move to next fallback model

                    if resp.status_code != 200:
                        raise LLMError(f"Gemini API 錯誤 ({resp.status_code}): {resp.text}")

                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if not candidates:
                        last_error = LLMError("Gemini API 未回傳任何候選結果。")
                        break

                    parts = candidates[0].get("content", {}).get("parts", [])
                    if not parts:
                        return ""
                    return parts[0].get("text", "")

        if last_status_code == 429 and isinstance(last_error, LLMRateLimitError):
            raise last_error
        if last_status_code == 503:
            raise LLMError(
                "Gemini API 目前高負載暫時無法服務 (503 UNAVAILABLE)，"
                "系統已自動重試並切換備援模型仍暫無可用容量，請稍候再試或暫時於設定切換其他引擎。"
            )
        if last_error:
            raise last_error
        raise LLMError("Gemini API 調用失敗。")

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
    ) -> str:
        if not self.api_key:
            raise LLMAuthenticationError("GEMINI_API_KEY 未設定，請於 .env 或設定面板中配置。")

        full_system = f"{SYSTEM_SECURITY_PREAMBLE}\n\n{system_prompt}" if system_prompt else SYSTEM_SECURITY_PREAMBLE

        payload = {
            "contents": [
                {"role": "user", "parts": [{"text": prompt}]}
            ],
            "system_instruction": {
                "parts": [{"text": full_system}]
            },
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": 8192,
            },
        }

        return await self._request_with_retry_and_fallback(payload)

    def _parse_structured_json(self, text: str, schema: Type[T]) -> T:
        """Parse and validate JSON output with tolerant cleanup for trailing commas / control chars."""
        clean_json = self._extract_json_block(text)
        try:
            return schema.model_validate_json(clean_json)
        except Exception:
            repaired = re.sub(r",(\s*[}\]])", r"\1", clean_json)
            parsed_obj = json.loads(repaired, strict=False)
            return schema.model_validate(parsed_obj)

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        system_prompt: Optional[str] = None,
        temperature: float = 0.1,
    ) -> T:
        if not self.api_key:
            raise LLMAuthenticationError("GEMINI_API_KEY 未設定，請於 .env 中配置。")

        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        structured_system = (
            f"{SYSTEM_SECURITY_PREAMBLE}\n\n"
            f"{system_prompt or ''}\n\n"
            f"You MUST output valid strict RFC 8259 JSON matching this JSON Schema:\n{schema_json}\n"
            f"Rules: every key and string must use double quotes, escape internal double quotes as \\\", "
            f"do not emit trailing commas, and do not include commentary outside the JSON block."
        )

        last_parse_err: Optional[Exception] = None
        for parse_attempt in range(2):
            payload = {
                "contents": [
                    {"role": "user", "parts": [{"text": prompt}]}
                ],
                "system_instruction": {
                    "parts": [{"text": structured_system}]
                },
                "generationConfig": {
                    "temperature": temperature if parse_attempt == 0 else min(0.3, temperature + 0.15),
                    "response_mime_type": "application/json",
                    "maxOutputTokens": 8192,
                },
            }

            text = await self._request_with_retry_and_fallback(payload)
            if not text:
                last_parse_err = LLMError("Gemini API 回傳空內容。")
                continue
            try:
                return self._parse_structured_json(text, schema)
            except Exception as e:
                last_parse_err = e
                print(
                    f"[GeminiClient] Structured JSON parse failed (attempt {parse_attempt + 1}/2): {e}",
                    flush=True,
                )

        raise LLMError(f"結構化輸出解析失敗: {str(last_parse_err)}")
