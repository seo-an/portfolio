# PDF 독립 페이지 변환

A5-4용 독립 Python Module. AWS, Hermes, Gateway, Slack, 파일 경로, 모델에 의존하지 않습니다.
`pypdf==7.2.0`는 이 도구의 전용 requirements.txt에 고정합니다. 기존 HR 및 Hermes 환경에는 추가 설치하지 않습니다.

```bash
uv run --no-project --with pypdf==7.2.0 python -B -m unittest discover -s pdf_tools/_tests -v
```

- `merge([pdf_bytes_a, pdf_bytes_b]) -> bytes`: 문서 순서와 각 문서의 페이지 순서를 유지.
- `split(pdf_bytes, [[1, 3], [4, 5]]) -> tuple[bytes, ...]`: 1부터 시작하는 양끝 포함 범위마다 PDF 하나. 순서 및 명시적 중복 범위 허용.
- 최초 계약: 입력·출력 각각 합계 2 MiB, 최대 16개 파일/범위, 입력·출력 각각 100페이지. 실제 업무 파일 지원 범위가 아니라 작은 동기식 원격 호출 검증 프로필입니다.
- 암호화 PDF는 거부합니다. 손상된 PDF는 고정 오류 코드로 실패합니다. 결과를 재열어 페이지 수를 검증합니다.
- 페이지 내용/순서 중심 작업입니다. 서명 유효성, 양식, 책갈피, 첨부, 문서 레벨 메타데이터 및 악성 PDF 제거를 보장하지 않습니다. 공개·합성 일반 PDF로 먼저 검증합니다. 파일 내용의 외부 전송 권한과 파일 수명은 호출자가 별도로 관리해야 합니다.
- PDF 페이지를 렌더링하는 작업이 아니며 OCR/LLM/Chromium을 사용하지 않습니다. 대용량·암호화·악성 입력의 격리 및 Artifact 연동은 별도 확장 과제입니다.

```python
from pdf_tools.transform import merge, split

with open("public-input.pdf", "rb") as f:
    parts = split(f.read(), [[1, 1], [2, 3]])
merged = merge(parts)
```

실제 문서를 처리할 때에는 출력 경로를 호출자가 지정하고 원본을 덮어쓰지 않습니다. Git에는 파일 본문이나 결과 PDF를 커밋하지 않습니다.
