import os
import json
from typing import Optional, Type
import httpx
from pydantic import BaseModel
from app.llm.base import BaseLLMClient, LLMError, LLMAuthenticationError, LLMRateLimitError, T
from app.core.security import SYSTEM_SECURITY_PREAMBLE

class OpenAIClient(BaseLLMClient):
    def __init__(
        self, 
        api_key: Optional[str] = None, 
        base_url: Optional[str] = None,
        model_name: str = "gpt-4o-mini"
    ):
        from app.core.config import settings
        self.api_key = api_key or os.getenv("OPENAI_API_KEY") or getattr(settings, "OPENAI_API_KEY", "")
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model_name = model_name

    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None, 
        temperature: float = 0.2
    ) -> str:
        if not self.api_key:
            raise LLMAuthenticationError("OPENAI_API_KEY 未設定，請於 .env 中配置。")

        full_system = f"{SYSTEM_SECURITY_PREAMBLE}\n\n{system_prompt}" if system_prompt else SYSTEM_SECURITY_PREAMBLE

        messages = [
            {"role": "system", "content": full_system},
            {"role": "user", "content": prompt}
        ]

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                resp = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                if resp.status_code == 401:
                    raise LLMAuthenticationError(f"OpenAI 驗證失敗: {resp.text}")
                elif resp.status_code == 429:
                    raise LLMRateLimitError(f"OpenAI 額度限制 (429): {resp.text}")
                elif resp.status_code != 200:
                    raise LLMError(f"OpenAI API 錯誤 ({resp.status_code}): {resp.text}")

                data = resp.json()
                return data["choices"][0]["message"]["content"]
            except httpx.RequestError as e:
                raise LLMError(f"連線至 OpenAI 相容端點失敗: {str(e)}")

    async def generate_structured(
        self, 
        prompt: str, 
        schema: Type[T], 
        system_prompt: Optional[str] = None,
        temperature: float = 0.1
    ) -> T:
        if not self.api_key:
            raise LLMAuthenticationError("OPENAI_API_KEY 未設定，請於 .env 中配置。")

        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        structured_system = (
            f"{SYSTEM_SECURITY_PREAMBLE}\n\n"
            f"{system_prompt or ''}\n\n"
            f"You MUST output valid JSON conforming to this JSON Schema:\n{schema_json}\n"
            f"Return ONLY the raw JSON object, without markdown formatting or introductory text."
        )

        messages = [
            {"role": "system", "content": structured_system},
            {"role": "user", "content": prompt}
        ]

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"}
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                resp = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                if resp.status_code == 401:
                    raise LLMAuthenticationError(f"OpenAI 驗證失敗: {resp.text}")
                elif resp.status_code == 429:
                    raise LLMRateLimitError(f"OpenAI 額度限制 (429): {resp.text}")
                elif resp.status_code != 200:
                    raise LLMError(f"OpenAI API 錯誤 ({resp.status_code}): {resp.text}")

                data = resp.json()
                raw_text = data["choices"][0]["message"]["content"]
                clean_json = self._extract_json_block(raw_text)
                return schema.model_validate_json(clean_json)
            except Exception as e:
                if isinstance(e, LLMError):
                    raise e
                raise LLMError(f"OpenAI 結構化輸出解析失敗: {str(e)}")
