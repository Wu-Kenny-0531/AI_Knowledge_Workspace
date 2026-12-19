from abc import ABC, abstractmethod
from typing import Optional, Type, TypeVar, Any
from pydantic import BaseModel
import json
import re

T = TypeVar("T", bound=BaseModel)

class LLMError(Exception):
    """Base exception for LLM-related errors."""
    pass

class LLMAuthenticationError(LLMError):
    """Raised when API key or authentication fails."""
    pass

class LLMRateLimitError(LLMError):
    """Raised when API quota or rate limit is exceeded."""
    pass

class BaseLLMClient(ABC):
    @abstractmethod
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None, 
        temperature: float = 0.2
    ) -> str:
        """Generate a raw text completion."""
        pass

    @abstractmethod
    async def generate_structured(
        self, 
        prompt: str, 
        schema: Type[T], 
        system_prompt: Optional[str] = None,
        temperature: float = 0.1
    ) -> T:
        """Generate structured output adhering to a Pydantic schema."""
        pass

    def _extract_json_block(self, text: str) -> str:
        """Extract JSON block from markdown code fences or raw text."""
        # Check for ```json ... ``` or ``` ... ```
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            return match.group(1).strip()
        # Fallback to finding first { or [ to last } or ]
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start:end + 1]
        return text.strip()
