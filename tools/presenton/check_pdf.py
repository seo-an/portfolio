"""Check the synthetic two-slide Presenton PDF without contacting a service."""

import argparse
from pathlib import Path
import subprocess
import sys
import unicodedata

EXPECTED_PAGES = (
    ("업무 개선 검증", "대상 24건", "완료 18건"),
    ("다음 단계", "재검토 6건", "완료율 75%"),
)
MAX_PDF_BYTES = 20 * 1024 * 1024


def normalize_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def validate_pages(text: str) -> None:
    # Poppler ends each page with a form feed, including the last page.
    pages = text.removesuffix("\f").split("\f")
    if len(pages) != len(EXPECTED_PAGES):
        raise ValueError(f"예상 페이지 수 {len(EXPECTED_PAGES)}, 실제 {len(pages)}")

    for number, (page, expected) in enumerate(zip(pages, EXPECTED_PAGES), 1):
        normalized = normalize_text(page)
        for phrase in expected:
            if phrase not in normalized:
                raise ValueError(f"{number}쪽에 예상 문구가 없습니다. {phrase}")


def check_pdf(path: Path) -> None:
    pdf = path.resolve(strict=True)
    if not pdf.is_file() or not 0 < pdf.stat().st_size <= MAX_PDF_BYTES:
        raise ValueError("20 MiB 이하의 비어 있지 않은 PDF 파일이 필요합니다.")
    with pdf.open("rb") as source:
        if source.read(5) != b"%PDF-":
            raise ValueError("PDF 헤더를 확인할 수 없습니다.")

    result = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-layout", str(pdf), "-"],
        capture_output=True,
        encoding="utf-8",
        timeout=20,
        check=False,
    )
    if result.returncode or "Syntax Error" in result.stderr:
        raise ValueError("PDF에서 텍스트를 읽을 수 없습니다.")
    validate_pages(result.stdout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    try:
        check_pdf(args.pdf)
    except FileNotFoundError as error:
        message = (
            "Poppler의 pdftotext를 설치해 주세요."
            if error.filename == "pdftotext"
            else "PDF 파일을 찾을 수 없습니다."
        )
        print(f"FAIL {message}", file=sys.stderr)
        return 1
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    print("PASS 2쪽의 합성 한국어 문구 및 수치 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
