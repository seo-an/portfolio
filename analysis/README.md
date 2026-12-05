# 독립 수치 분석 모듈

`descriptive.py`는 숫자와 결측값(JSON null)의 단일 배열을 받아 기술통계를 산출한다. Python 표준 라이브러리만 사용하며 AWS, Hermes, Docker, LLM과 독립적으로 실행된다. 추가 패키지 설치는 필요 없다. 기존 Bhandara 및 HR 파일 처리 계약을 변경하지 않는다.

```bash
printf '%s\n' '{"values":[1,2,3,4,5,null]}' | uv run --no-project python -I -B analysis/descriptive.py
```

입력: JSON 객체의 `values` 배열 하나, 1~512개, CLI 최대 8192바이트. bool/문자열/비유한 수는 오류. 결측을 0으로 바꾸거나 임의 대치하지 않는다. 출력: 전체/유효/결측 건수, 평균·중앙값·최소·최대·표본 표준편차(n-1). 유효값이 없으면 통계량 null, 유효값 1개면 표본 표준편차 null. 추론통계나 심리측정 검증을 주장하지 않는다.

```bash
uv run --no-project python -B -m unittest discover -s analysis/_tests -v
```

일반 분석 기능이며 인프라 수명 관리/승인/호출은 agent-config의 책임이다. 현재 AWS SSM으로 전달하는 자료는 합성·공개 숫자에만 한정하며 실제 HR/개인 데이터는 기존 승인된 파일 처리 경로를 활용한다.
