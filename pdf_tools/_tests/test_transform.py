from io import BytesIO
import unittest
from unittest.mock import patch

from pypdf import PdfReader, PdfWriter
from pdf_tools import transform


def fixture(*widths, encrypted=False):
    writer = PdfWriter()
    for width in widths:
        writer.add_blank_page(width=width, height=200)
    if encrypted:
        writer.encrypt("synthetic-password")
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


def widths(data):
    return [int(page.mediabox.width) for page in PdfReader(BytesIO(data), strict=True).pages]


class PDFTransformTests(unittest.TestCase):
    def test_merge_order_and_unchanged_inputs(self):
        a, b = fixture(101, 102), fixture(201, 202)
        self.assertEqual(widths(transform.merge([a, b])), [101, 102, 201, 202])
        self.assertEqual(widths(a), [101, 102])
        self.assertEqual(widths(b), [201, 202])

    def test_split_inclusive_ranges_and_explicit_order(self):
        data = fixture(101, 102, 103, 104)
        result = transform.split(data, [[3, 4], [1, 1], [2, 3]])
        self.assertEqual([widths(item) for item in result],
                         [[103, 104], [101], [102, 103]])

    def test_invalid_ranges(self):
        data = fixture(100, 200)
        for spans in ([], [[0, 1]], [[2, 1]], [[1, 3]], [[True, 2]], [[1]], ["1-2"]):
            with self.subTest(spans=spans), self.assertRaises(transform.PDFError):
                transform.split(data, spans)

    def test_invalid_and_encrypted_inputs(self):
        for data in (b"not PDF", b"%PDF-invalid", fixture(100, encrypted=True)):
            with self.subTest(prefix=data[:12]), self.assertRaises(transform.PDFError):
                transform.merge([data])
        with self.assertRaisesRegex(transform.PDFError, "INVALID_FILE_COUNT"):
            transform.merge([])

    def test_aggregate_limits(self):
        data = fixture(100, 200)
        with patch.object(transform, "MAX_BYTES", len(data)-1):
            with self.assertRaisesRegex(transform.PDFError, "INPUT_TOO_LARGE"):
                transform.merge([data])
        with patch.object(transform, "MAX_PAGES", 3):
            with self.assertRaisesRegex(transform.PDFError, "TOO_MANY_PAGES"):
                transform.merge([data, data])
            with self.assertRaisesRegex(transform.PDFError, "TOO_MANY_PAGES"):
                transform.split(data, [[1, 2], [1, 2]])

    def test_bounded_output(self):
        with self.assertRaisesRegex(transform.PDFError, "OUTPUT_TOO_LARGE"):
            transform._write_pages(list(PdfReader(BytesIO(fixture(100))).pages), 64)
        data = fixture(100, 200)
        with patch.object(transform, "MAX_BYTES", len(data)):
            with self.assertRaisesRegex(transform.PDFError, "OUTPUT_TOO_LARGE"):
                transform.split(data, [[1, 1], [2, 2]])


if __name__ == "__main__":
    unittest.main()
