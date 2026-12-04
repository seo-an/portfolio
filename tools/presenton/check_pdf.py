"""Check the synthetic two-slide Presenton PDF without contacting a service."""

import argparse
from collections.abc import Sequence
from pathlib import Path
import sys
import unicodedata

EXPECTED_PAGES = (
    ("업무 개선 검증", "대상 24건", "완료 18건"),
    ("다음 단계", "재검토 6건", "완료율 75%"),
)
MAX_PDF_BYTES = 20 * 1024 * 1024


def normalize_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def validate_pages(pages: Sequence[str]) -> None:
    if len(pages) != len(EXPECTED_PAGES):
        raise ValueError(f"예상 페이지 수 {len(EXPECTED_PAGES)}, 실제 {len(pages)}")

    for number, (page, expected) in enumerate(zip(pages, EXPECTED_PAGES), 1):
        normalized = normalize_text(page)
        for phrase in expected:
            if phrase not in normalized:
                raise ValueError(f"{number}쪽에 예상 문구가 없습니다. {phrase}")


def check_pdf(path: Path) -> None:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    pdf = path.resolve(strict=True)
    if not pdf.is_file() or not 0 < pdf.stat().st_size <= MAX_PDF_BYTES:
        raise ValueError("20 MiB 이하의 비어 있지 않은 PDF 파일이 필요합니다.")

    try:
        with pdf.open("rb") as source:
            reader = PdfReader(source, strict=True)
            if reader.is_encrypted:
                raise ValueError("암호화된 PDF는 검증할 수 없습니다.")
            page_count = len(reader.pages)
            if page_count != len(EXPECTED_PAGES):
                raise ValueError(f"예상 페이지 수 {len(EXPECTED_PAGES)}, 실제 {page_count}")
            validate_pages([page.extract_text() for page in reader.pages])
    except PdfReadError:
        raise ValueError("PDF에서 텍스트를 읽을 수 없습니다.") from None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    try:
        check_pdf(args.pdf)
    except ModuleNotFoundError as error:
        if error.name != "pypdf":
            raise
        print("FAIL 현재 venv에 pypdf가 없습니다. RUNBOOK의 의존성 확인 절차를 참고하세요.",
              file=sys.stderr)
        return 1
    except (ValueError, OSError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    print("PASS 2쪽의 합성 한국어 문구 및 수치 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
