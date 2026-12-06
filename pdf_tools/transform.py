"""Independent page-level PDF transformations, with bytes in/bytes out.

No cloud, filesystem, network, model, or implicit input discovery.
Not a sanitizer, OCR engine, or digital-signature preserving editor.
"""
from __future__ import annotations

from io import BytesIO
from pypdf import PdfReader, PdfWriter

MAX_BYTES = 2 * 1024 * 1024
MAX_FILES = 16
MAX_PAGES = 100


class PDFError(ValueError):
    """Fixed public error codes; no source content in exceptions."""


class BoundedBuffer(BytesIO):
    def __init__(self, limit):
        super().__init__()
        self.limit = limit

    def write(self, data):
        if self.tell() + len(data) > self.limit:
            raise PDFError("OUTPUT_TOO_LARGE")
        return super().write(data)


def _readers(documents):
    if type(documents) not in (tuple, list) or not 1 <= len(documents) <= MAX_FILES:
        raise PDFError("INVALID_FILE_COUNT")
    if any(type(data) is not bytes or not data.startswith(b"%PDF-")
           for data in documents):
        raise PDFError("INVALID_PDF")
    if sum(map(len, documents)) > MAX_BYTES:
        raise PDFError("INPUT_TOO_LARGE")
    readers = []
    page_count = 0
    for data in documents:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise PDFError("ENCRYPTED_PDF_UNSUPPORTED")
        count = len(reader.pages)
        if count < 1:
            raise PDFError("EMPTY_PDF")
        page_count += count
        if page_count > MAX_PAGES:
            raise PDFError("TOO_MANY_PAGES")
        readers.append(reader)
    return readers


def _write_pages(pages, limit):
    writer = PdfWriter()
    for page in pages:
        # Page-level transformation, not document-level cloning.
        writer.add_page(page)
    with BoundedBuffer(limit) as stream:
        writer.write(stream)
        data = stream.getvalue()
    # Re-open actual output: the expected page count must survive serialization.
    result = PdfReader(BytesIO(data), strict=True)
    if result.is_encrypted or len(result.pages) != len(pages):
        raise PDFError("OUTPUT_INVALID")
    return data


def merge(documents):
    """Preserve document order and original page order; return one PDF."""
    try:
        readers = _readers(documents)
        return _write_pages([p for r in readers for p in r.pages], MAX_BYTES)
    except PDFError:
        raise
    except Exception:
        raise PDFError("PDF_TRANSFORM_FAILED") from None


def split(document, ranges):
    """Return one PDF per inclusive, one-based range in caller order.

    Overlapping ranges are valid (explicit page reuse), subject to output limits.
    """
    try:
        if type(ranges) not in (tuple, list) or not 1 <= len(ranges) <= MAX_FILES:
            raise PDFError("INVALID_RANGES")
        reader = _readers([document])[0]
        validated = []
        count = 0
        for span in ranges:
            if (type(span) not in (tuple, list) or len(span) != 2
                    or any(type(n) is not int for n in span)):
                raise PDFError("INVALID_RANGE")
            first, last = span
            if not 1 <= first <= last <= len(reader.pages):
                raise PDFError("INVALID_RANGE")
            count += last-first+1
            if count > MAX_PAGES:
                raise PDFError("TOO_MANY_PAGES")
            validated.append((first, last))
        outputs = []
        remaining = MAX_BYTES
        for first, last in validated:
            data = _write_pages(list(reader.pages[first-1:last]), remaining)
            outputs.append(data)
            remaining -= len(data)
        return tuple(outputs)
    except PDFError:
        raise
    except Exception:
        raise PDFError("PDF_TRANSFORM_FAILED") from None
