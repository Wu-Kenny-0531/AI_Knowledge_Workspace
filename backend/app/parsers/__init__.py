import os
from app.parsers.base import BaseParser, ParsedDocument
from app.parsers.pdf_parser import PDFParser
from app.parsers.docx_parser import DOCXParser
from app.parsers.txt_parser import TXTParser
from app.parsers.chunker import TextChunker, ChunkData

def get_parser_for_file(filename: str) -> BaseParser:
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".pdf":
        return PDFParser()
    elif ext in [".docx", ".doc"]:
        return DOCXParser()
    elif ext in [".txt", ".md", ".json"]:
        return TXTParser()
    else:
        raise ValueError(f"不支援的檔案格式: {ext}。僅支援 PDF, DOCX, TXT。")
