import os
from typing import Optional
from app.llm.base import BaseLLMClient
from app.llm.gemini_adapter import GeminiClient
from app.llm.openai_adapter import OpenAIClient
from app.llm.ollama_adapter import OllamaClient
from app.llm.mock_adapter import MockLLMClient

from app.core.config import settings

def get_llm_client(
    provider: Optional[str] = None, 
    model_name: Optional[str] = None
) -> BaseLLMClient:
    """
    Factory function to instantiate the selected LLM provider.
    Priority order:
    1. Explicit function argument
    2. Environment variable LLM_PROVIDER or settings.LLM_PROVIDER
    3. Auto-detection based on available API keys
    4. Fallback to MockLLMClient
    """
    selected_provider = (provider or os.getenv("LLM_PROVIDER") or settings.LLM_PROVIDER or "mock").lower()

    if selected_provider == "gemini":
        model = model_name or os.getenv("GEMINI_MODEL") or settings.GEMINI_MODEL or "gemini-3.5-flash-lite"
        api_key = os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY
        return GeminiClient(api_key=api_key, model_name=model)
    elif selected_provider == "openai":
        model = model_name or os.getenv("OPENAI_MODEL") or settings.OPENAI_MODEL or "gpt-4o-mini"
        api_key = os.getenv("OPENAI_API_KEY") or settings.OPENAI_API_KEY
        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        return OpenAIClient(api_key=api_key, base_url=base_url, model_name=model)
    elif selected_provider == "ollama":
        model = model_name or os.getenv("OLLAMA_MODEL") or settings.OLLAMA_MODEL or "llama3.2"
        base_url = os.getenv("OLLAMA_BASE_URL") or settings.OLLAMA_BASE_URL or "http://localhost:11434"
        return OllamaClient(base_url=base_url, model_name=model)
    elif selected_provider == "mock":
        return MockLLMClient()
    else:
        raise ValueError(f"未知的 LLM Provider: {selected_provider}。支援: gemini, openai, ollama, mock。")
