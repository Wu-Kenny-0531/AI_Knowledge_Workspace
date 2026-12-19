import os
import json
from typing import Optional, Type
import httpx
from pydantic import BaseModel
from app.llm.base import BaseLLMClient, LLMError, T
from app.core.security import SYSTEM_SECURITY_PREAMBLE

class OllamaClient(BaseLLMClient):
    def __init__(
        self, 
        base_url: Optional[str] = None, 
        model_name: str = "llama3.2"
    ):
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        self.model_name = model_name

    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None, 
        temperature: float = 0.2
    ) -> str:
        full_system = f"{SYSTEM_SECURITY_PREAMBLE}\n\n{system_prompt}" if system_prompt else SYSTEM_SECURITY_PREAMBLE

        messages = [
            {"role": "system", "content": full_system},
            {"role": "user", "content": prompt}
        ]

        payload = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature}
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
                if resp.status_code != 200:
                    raise LLMError(f"Ollama 回應錯誤 ({resp.status_code}): {resp.text}")

                data = resp.json()
                return data.get("message", {}).get("content", "")
            except httpx.ConnectError:
                raise LLMError(f"無法連線至本地 Ollama 服務 ({self.base_url})，請確認 Ollama 正在運行。")
            except httpx.RequestError as e:
                raise LLMError(f"Ollama 請求失敗: {str(e)}")

    async def generate_structured(
        self, 
        prompt: str, 
        schema: Type[T], 
        system_prompt: Optional[str] = None,
        temperature: float = 0.1
    ) -> T:
        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        structured_system = (
            f"{SYSTEM_SECURITY_PREAMBLE}\n\n"
            f"{system_prompt or ''}\n\n"
            f"You MUST output valid JSON conforming strictly to this JSON Schema:\n{schema_json}\n"
            f"Return ONLY valid JSON."
        )

        messages = [
            {"role": "system", "content": structured_system},
            {"role": "user", "content": prompt}
        ]

        payload = {
            "model": self.model_name,
            "messages": messages,
            "format": "json",
            "stream": False,
            "options": {"temperature": temperature}
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
                if resp.status_code != 200:
                    raise LLMError(f"Ollama 回應錯誤 ({resp.status_code}): {resp.text}")

                data = resp.json()
                content = data.get("message", {}).get("content", "")
                clean_json = self._extract_json_block(content)
                return schema.model_validate_json(clean_json)
            except Exception as e:
                if isinstance(e, LLMError):
                    raise e
                raise LLMError(f"Ollama 結構化輸出解析失敗: {str(e)}")
