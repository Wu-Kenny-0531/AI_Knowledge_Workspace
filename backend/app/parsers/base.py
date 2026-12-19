from abc import ABC, abstractmethod
from typing import List, Optional
from pydantic import BaseModel

class ParsedPage(BaseModel):
    page_number: int  # 1-indexed
    text: str

class ParsedDocument(BaseModel):
    filename: str
    file_type: str
    total_pages: int
    full_text: str
    pages: List[ParsedPage]

class BaseParser(ABC):
    @abstractmethod
    def parse(self, file_path: str) -> ParsedDocument:
        """Parse file and return structured document with page-level texts."""
        pass
