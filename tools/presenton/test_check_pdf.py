from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unicodedata
import unittest
from unittest.mock import patch

from check_pdf import check_pdf, validate_pages

PAGE_ONE = "업무 개선 검증\n대상 24건\n완료 18건"
PAGE_TWO = "다음 단계\n재검토 6건\n완료율 75%"
EXTRACTED = f"{PAGE_ONE}\f{PAGE_TWO}\f"


class PresentonPdfTest(unittest.TestCase):
    def test_passes_with_normalized_korean_and_whitespace(self):
        validate_pages(unicodedata.normalize("NFD", EXTRACTED.replace(" ", "  ")))

    def test_wrong_page_content_or_count_fails(self):
        for extracted in (
            f"{PAGE_TWO}\f{PAGE_ONE}\f",
            EXTRACTED.replace("75%", "70%"),
            f"{EXTRACTED}\f",
            PAGE_ONE,
        ):
            with self.subTest(extracted=extracted), self.assertRaises(ValueError):
                validate_pages(extracted)

    def test_invokes_poppler_with_absolute_path(self):
        with TemporaryDirectory() as directory, patch("check_pdf.subprocess.run") as run:
            pdf = Path(directory) / "-deck.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            run.return_value = CompletedProcess([], 0, EXTRACTED, "")
            check_pdf(pdf)
            self.assertEqual(run.call_args.args[0][-2:], [str(pdf.resolve()), "-"])
            self.assertEqual(run.call_args.kwargs["timeout"], 20)

    def test_non_pdf_fails_before_poppler(self):
        with TemporaryDirectory() as directory, patch("check_pdf.subprocess.run") as run:
            pdf = Path(directory) / "deck.pdf"
            pdf.write_text("<html>error</html>")
            with self.assertRaises(ValueError):
                check_pdf(pdf)
            run.assert_not_called()

    def test_poppler_error_fails_even_with_expected_text(self):
        with TemporaryDirectory() as directory, patch("check_pdf.subprocess.run") as run:
            pdf = Path(directory) / "deck.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            for code, stderr in ((1, ""), (0, "Syntax Error: broken page")):
                with self.subTest(code=code, stderr=stderr), self.assertRaises(ValueError):
                    run.return_value = CompletedProcess([], code, EXTRACTED, stderr)
                    check_pdf(pdf)
