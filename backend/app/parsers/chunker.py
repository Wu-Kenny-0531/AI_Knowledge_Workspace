from typing import List, Optional
from pydantic import BaseModel
from app.parsers.base import ParsedDocument

class ChunkData(BaseModel):
    chunk_index: int
    page_number: int
    start_char: Optional[int] = None
    end_char: Optional[int] = None
    content: str

class TextChunker:
    def __init__(self, chunk_size: int = 600, chunk_overlap: int = 100):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_document(self, doc: ParsedDocument) -> List[ChunkData]:
        chunks: List[ChunkData] = []
        chunk_idx = 0
        running_char_offset = 0

        for page in doc.pages:
            page_text = page.text.strip()
            if not page_text:
                continue

            # Split page text into overlapping windows
            start = 0
            page_len = len(page_text)

            while start < page_len:
                end = start + self.chunk_size
                if end < page_len:
                    # Attempt to break at the last newline or period before end
                    break_point = page_text.rfind("\n", start, end)
                    if break_point == -1 or break_point <= start + (self.chunk_size // 2):
                        break_point = page_text.rfind("。", start, end)
                    if break_point == -1 or break_point <= start + (self.chunk_size // 2):
                        break_point = page_text.rfind(". ", start, end)

                    if break_point != -1 and break_point > start:
                        end = break_point + 1

                chunk_text = page_text[start:end].strip()
                if chunk_text:
                    chunks.append(ChunkData(
                        chunk_index=chunk_idx,
                        page_number=page.page_number,
                        start_char=running_char_offset + start,
                        end_char=running_char_offset + end,
                        content=chunk_text
                    ))
                    chunk_idx += 1

                if end >= page_len:
                    break

                # Advance with overlap
                start = max(start + 1, end - self.chunk_overlap)

            running_char_offset += page_len + 2  # plus delimiter

        return chunks
