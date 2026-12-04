from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unicodedata
import unittest
from unittest.mock import Mock, patch

from pypdf import PdfWriter

from check_pdf import check_pdf, validate_pages

PAGE_ONE = "업무 개선 검증\n대상 24건\n완료 18건"
PAGE_TWO = "다음 단계\n재검토 6건\n완료율 75%"


class PresentonPdfTest(unittest.TestCase):
    def test_passes_with_normalized_korean_and_whitespace(self):
        pages = [unicodedata.normalize("NFD", page.replace(" ", "  "))
                 for page in (PAGE_ONE, PAGE_TWO)]
        validate_pages(pages)

    def test_wrong_page_content_or_count_fails(self):
        for pages in (
            [PAGE_TWO, PAGE_ONE],
            [PAGE_ONE, PAGE_TWO.replace("75%", "70%")],
            [PAGE_ONE, PAGE_TWO, ""],
            [PAGE_ONE],
        ):
            with self.subTest(pages=pages), self.assertRaises(ValueError):
                validate_pages(pages)

    def test_reads_text_from_pdf_pages_in_order(self):
        pages = [Mock(extract_text=Mock(return_value=text)) for text in (PAGE_ONE, PAGE_TWO)]
        reader = SimpleNamespace(is_encrypted=False, pages=pages)
        with TemporaryDirectory() as directory, patch("pypdf.PdfReader", return_value=reader):
            pdf = Path(directory) / "deck.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            check_pdf(pdf)
        for page in pages:
            page.extract_text.assert_called_once_with()

    def test_non_pdf_fails(self):
        with TemporaryDirectory() as directory:
            pdf = Path(directory) / "deck.pdf"
            pdf.write_bytes(b"<html>error</html>")
            with self.assertRaisesRegex(ValueError, "PDF에서 텍스트를 읽을 수 없습니다"):
                check_pdf(pdf)

    def test_encrypted_pdf_fails(self):
        with TemporaryDirectory() as directory:
            pdf = Path(directory) / "deck.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            writer.encrypt("fixture-password")
            writer.write(pdf)
            with self.assertRaisesRegex(ValueError, "암호화된 PDF"):
                check_pdf(pdf)
