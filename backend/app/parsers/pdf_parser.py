import os
import fitz  # PyMuPDF
from app.parsers.base import BaseParser, ParsedDocument, ParsedPage

class PDFParser(BaseParser):
    def parse(self, file_path: str) -> ParsedDocument:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PDF file not found: {file_path}")

        filename = os.path.basename(file_path)
        pages = []
        full_text_parts = []

        with fitz.open(file_path) as doc:
            total_pages = len(doc)
            for page_index in range(total_pages):
                page = doc[page_index]
                page_text = page.get_text("text").strip()
                page_number = page_index + 1  # 1-indexed for human readability

                if page_text:
                    pages.append(ParsedPage(
                        page_number=page_number,
                        text=page_text
                    ))
                    full_text_parts.append(f"--- [Page {page_number}] ---\n{page_text}")
                else:
                    pages.append(ParsedPage(
                        page_number=page_number,
                        text=""
                    ))

        return ParsedDocument(
            filename=filename,
            file_type="pdf",
            total_pages=total_pages,
            full_text="\n\n".join(full_text_parts),
            pages=pages
        )
