import os
from docx import Document as DocxReader
from app.parsers.base import BaseParser, ParsedDocument, ParsedPage

class DOCXParser(BaseParser):
    def parse(self, file_path: str) -> ParsedDocument:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"DOCX file not found: {file_path}")

        filename = os.path.basename(file_path)
        doc = DocxReader(file_path)

        text_blocks = []

        # Extract text from paragraphs
        for p in doc.paragraphs:
            text = p.text.strip()
            if text:
                text_blocks.append(text)

        # Extract text from tables
        for table in doc.tables:
            for row in table.rows:
                row_texts = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_texts:
                    text_blocks.append(" | ".join(row_texts))

        full_text = "\n\n".join(text_blocks)

        # In DOCX without physical page breaks, we group paragraphs into logical virtual pages
        # (approx. 1000 characters per virtual page) to allow structured citation
        pages = []
        if not text_blocks:
            pages.append(ParsedPage(page_number=1, text=""))
            total_pages = 1
        else:
            current_page_text = []
            current_length = 0
            page_num = 1

            for block in text_blocks:
                current_page_text.append(block)
                current_length += len(block)
                if current_length >= 1000:
                    pages.append(ParsedPage(
                        page_number=page_num,
                        text="\n\n".join(current_page_text)
                    ))
                    page_num += 1
                    current_page_text = []
                    current_length = 0

            if current_page_text:
                pages.append(ParsedPage(
                    page_number=page_num,
                    text="\n\n".join(current_page_text)
                ))

            total_pages = len(pages)

        return ParsedDocument(
            filename=filename,
            file_type="docx",
            total_pages=total_pages,
            full_text=full_text,
            pages=pages
        )
