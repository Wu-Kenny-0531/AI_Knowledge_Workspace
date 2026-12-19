import os
import re
from pathlib import Path
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.core.config import settings, BASE_DIR
from app.llm.factory import get_llm_client

router = APIRouter(prefix="/settings", tags=["Settings"])

class LLMSettingsResponse(BaseModel):
    provider: str
    gemini_api_key_configured: bool
    gemini_model: str
    openai_api_key_configured: bool
    openai_model: str
    openai_base_url: Optional[str] = "https://api.openai.com/v1"
    ollama_base_url: str
    ollama_model: str

class LLMSettingsUpdate(BaseModel):
    provider: str
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None
    openai_api_key: Optional[str] = None
    openai_model: Optional[str] = None
    openai_base_url: Optional[str] = None
    ollama_base_url: Optional[str] = None
    ollama_model: Optional[str] = None

class TestConnectionRequest(BaseModel):
    provider: str
    api_key: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None

def _persist_to_env_file(updates: Dict[str, str]):
    env_paths = [
        BASE_DIR.parent / ".env",
        BASE_DIR / ".env"
    ]
    for env_path in env_paths:
        if not env_path.exists():
            continue
        try:
            content = env_path.read_text(encoding="utf-8")
            lines = content.splitlines()
            new_lines = []
            keys_updated = set()
            
            for line in lines:
                matched = False
                for k, v in updates.items():
                    if re.match(rf"^\s*#?\s*{k}\s*=", line):
                        new_lines.append(f'{k}="{v}"')
                        keys_updated.add(k)
                        matched = True
                        break
                if not matched:
                    new_lines.append(line)
            
            # Append any keys that weren't present
            for k, v in updates.items():
                if k not in keys_updated:
                    new_lines.append(f'{k}="{v}"')
            
            env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        except Exception as e:
            print(f"[Settings] Error writing to {env_path}: {e}")

@router.get("/llm", response_model=LLMSettingsResponse)
async def get_llm_settings():
    provider = os.getenv("LLM_PROVIDER", settings.LLM_PROVIDER).lower()
    gemini_key = os.getenv("GEMINI_API_KEY", settings.GEMINI_API_KEY)
    openai_key = os.getenv("OPENAI_API_KEY", settings.OPENAI_API_KEY)
    
    return LLMSettingsResponse(
        provider=provider,
        gemini_api_key_configured=bool(gemini_key and len(gemini_key.strip()) > 5),
        gemini_model=os.getenv("GEMINI_MODEL", settings.GEMINI_MODEL),
        openai_api_key_configured=bool(openai_key and len(openai_key.strip()) > 5),
        openai_model=os.getenv("OPENAI_MODEL", settings.OPENAI_MODEL),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", settings.OLLAMA_BASE_URL),
        ollama_model=os.getenv("OLLAMA_MODEL", settings.OLLAMA_MODEL)
    )

@router.post("/llm")
async def update_llm_settings(payload: LLMSettingsUpdate):
    provider = payload.provider.lower()
    if provider not in {"mock", "gemini", "openai", "ollama"}:
        raise HTTPException(status_code=400, detail=f"不支援的模型提供者: {provider}")

    env_updates: Dict[str, str] = {"LLM_PROVIDER": provider}
    
    # Update runtime state
    settings.LLM_PROVIDER = provider
    os.environ["LLM_PROVIDER"] = provider

    if payload.gemini_model:
        settings.GEMINI_MODEL = payload.gemini_model
        os.environ["GEMINI_MODEL"] = payload.gemini_model
        env_updates["GEMINI_MODEL"] = payload.gemini_model
    if payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        settings.GEMINI_API_KEY = payload.gemini_api_key.strip()
        os.environ["GEMINI_API_KEY"] = payload.gemini_api_key.strip()
        env_updates["GEMINI_API_KEY"] = payload.gemini_api_key.strip()
    elif settings.GEMINI_API_KEY:
        os.environ["GEMINI_API_KEY"] = settings.GEMINI_API_KEY

    if payload.openai_model:
        settings.OPENAI_MODEL = payload.openai_model
        os.environ["OPENAI_MODEL"] = payload.openai_model
        env_updates["OPENAI_MODEL"] = payload.openai_model
    if payload.openai_base_url:
        os.environ["OPENAI_BASE_URL"] = payload.openai_base_url.strip()
        env_updates["OPENAI_BASE_URL"] = payload.openai_base_url.strip()
    if payload.openai_api_key is not None and payload.openai_api_key.strip():
        settings.OPENAI_API_KEY = payload.openai_api_key.strip()
        os.environ["OPENAI_API_KEY"] = payload.openai_api_key.strip()
        env_updates["OPENAI_API_KEY"] = payload.openai_api_key.strip()
    elif settings.OPENAI_API_KEY:
        os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY

    if payload.ollama_base_url:
        settings.OLLAMA_BASE_URL = payload.ollama_base_url.strip()
        os.environ["OLLAMA_BASE_URL"] = payload.ollama_base_url.strip()
        env_updates["OLLAMA_BASE_URL"] = payload.ollama_base_url.strip()
    if payload.ollama_model:
        settings.OLLAMA_MODEL = payload.ollama_model.strip()
        os.environ["OLLAMA_MODEL"] = payload.ollama_model.strip()
        env_updates["OLLAMA_MODEL"] = payload.ollama_model.strip()

    # Persist to .env
    _persist_to_env_file(env_updates)

    return {
        "message": f"模型引擎已成功切換為 {provider.upper()}，即時生效。",
        "current_provider": provider
    }

@router.post("/test")
async def test_llm_connection(req: TestConnectionRequest):
    """Test model connection with a quick ping message."""
    prov = req.provider.lower()
    try:
        if prov == "gemini":
            from app.llm.gemini_adapter import GeminiClient
            client = GeminiClient(
                api_key=req.api_key or os.getenv("GEMINI_API_KEY", settings.GEMINI_API_KEY),
                model_name=req.model or os.getenv("GEMINI_MODEL", settings.GEMINI_MODEL)
            )
        elif prov == "openai":
            from app.llm.openai_adapter import OpenAIClient
            client = OpenAIClient(
                api_key=req.api_key or os.getenv("OPENAI_API_KEY", settings.OPENAI_API_KEY),
                base_url=req.base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
                model_name=req.model or os.getenv("OPENAI_MODEL", settings.OPENAI_MODEL)
            )
        elif prov == "ollama":
            from app.llm.ollama_adapter import OllamaClient
            client = OllamaClient(
                base_url=req.base_url or os.getenv("OLLAMA_BASE_URL", settings.OLLAMA_BASE_URL),
                model_name=req.model or os.getenv("OLLAMA_MODEL", settings.OLLAMA_MODEL)
            )
        else:
            return {"status": "ok", "message": "Mock 模式無需測試連線，隨時可正常運行。"}

        resp = await client.generate("請回覆『連線測試成功』這六個字。", temperature=0.1)
        return {
            "status": "ok",
            "message": f"連線測試成功！模型回傳：{resp.strip()[:100]}"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"連線失敗: {str(e)}")
