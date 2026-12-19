import os
from app.parsers.base import BaseParser, ParsedDocument, ParsedPage

class TXTParser(BaseParser):
    def parse(self, file_path: str) -> ParsedDocument:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"TXT file not found: {file_path}")

        filename = os.path.basename(file_path)

        # Try UTF-8 first, fallback to CP950/GB18030/latin-1
        content = ""
        for encoding in ["utf-8", "utf-8-sig", "cp950", "gb18030", "latin-1"]:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    content = f.read()
                break
            except (UnicodeDecodeError, LookupError):
                continue

        lines = [line.strip() for line in content.splitlines() if line.strip()]
        full_text = "\n".join(lines)

        pages = []
        if not lines:
            pages.append(ParsedPage(page_number=1, text=""))
            total_pages = 1
        else:
            current_page_text = []
            current_length = 0
            page_num = 1

            for line in lines:
                current_page_text.append(line)
                current_length += len(line)
                if current_length >= 1000:
                    pages.append(ParsedPage(
                        page_number=page_num,
                        text="\n".join(current_page_text)
                    ))
                    page_num += 1
                    current_page_text = []
                    current_length = 0

            if current_page_text:
                pages.append(ParsedPage(
                    page_number=page_num,
                    text="\n".join(current_page_text)
                ))

            total_pages = len(pages)

        return ParsedDocument(
            filename=filename,
            file_type="txt",
            total_pages=total_pages,
            full_text=full_text,
            pages=pages
        )
