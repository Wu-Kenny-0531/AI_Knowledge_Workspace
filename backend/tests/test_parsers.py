import os
import fitz
from docx import Document as DocxWriter
from app.parsers.pdf_parser import PDFParser
from app.parsers.docx_parser import DOCXParser
from app.parsers.txt_parser import TXTParser
from app.parsers.chunker import TextChunker

def test_pdf_parsing_and_chunking():
    test_pdf_path = "test_sample.pdf"
    doc = fitz.open()

    # Page 1
    page1 = doc.new_page()
    page1.insert_text((50, 50), "This is page 1 of our research paper on artificial intelligence systems.")

    # Page 2
    page2 = doc.new_page()
    page2.insert_text((50, 50), "This is page 2 discussing contradiction analysis in multiple documents.")

    doc.save(test_pdf_path)
    doc.close()

    try:
        parser = PDFParser()
        parsed = parser.parse(test_pdf_path)
        assert parsed.total_pages == 2
        assert len(parsed.pages) == 2
        assert parsed.pages[0].page_number == 1
        assert "page 1" in parsed.pages[0].text
        assert parsed.pages[1].page_number == 2
        assert "page 2" in parsed.pages[1].text

        chunker = TextChunker(chunk_size=200, chunk_overlap=20)
        chunks = chunker.chunk_document(parsed)
        assert len(chunks) >= 2
        assert chunks[0].page_number == 1
        assert chunks[1].page_number == 2
        print("✓ PDF Parser & Chunker verification PASSED!")
    finally:
        if os.path.exists(test_pdf_path):
            os.remove(test_pdf_path)

def test_docx_parsing():
    test_docx_path = "test_sample.docx"
    doc = DocxWriter()
    doc.add_heading("Research Overview", level=1)
    doc.add_paragraph("Paragraph 1 on knowledge workspace systems.")
    doc.save(test_docx_path)

    try:
        parser = DOCXParser()
        parsed = parser.parse(test_docx_path)
        assert parsed.total_pages >= 1
        assert "Paragraph 1" in parsed.full_text
        print("✓ DOCX Parser verification PASSED!")
    finally:
        if os.path.exists(test_docx_path):
            os.remove(test_docx_path)

def test_txt_parsing():
    test_txt_path = "test_sample.txt"
    with open(test_txt_path, "w", encoding="utf-8") as f:
        f.write("Line 1: UTF-8 encoding support test.\nLine 2: Knowledge accumulation test.")

    try:
        parser = TXTParser()
        parsed = parser.parse(test_txt_path)
        assert parsed.total_pages >= 1
        assert "Line 1" in parsed.full_text
        print("✓ TXT Parser verification PASSED!")
    finally:
        if os.path.exists(test_txt_path):
            os.remove(test_txt_path)

if __name__ == "__main__":
    test_pdf_parsing_and_chunking()
    test_docx_parsing()
    test_txt_parsing()
    print("All parser tests completed successfully!")
