from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel

class DocumentChunkResponse(BaseModel):
    id: str
    chunk_index: int
    page_number: Optional[int] = None
    start_char: Optional[int] = None
    end_char: Optional[int] = None
    content: str
    created_at: datetime

    class Config:
        from_attributes = True

class DocumentResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    file_size: int
    file_hash: str
    parse_status: str
    error_message: Optional[str] = None
    chunk_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class DocumentDetailResponse(DocumentResponse):
    chunks: List[DocumentChunkResponse] = []
    preview_text: Optional[str] = None

class DocumentUploadResponse(BaseModel):
    message: str
    documents: List[DocumentResponse]
