# Presenton 한국어 PDF 검증

Presenton에서 합성 슬라이드 두 장을 만든 뒤 PDF에 페이지 순서, 한글 문구, 수치가 보존되는지 확인한다. Mac의 VS Code 터미널에서 시작할 수 있다. PDF를 내려받은 뒤에는 Presenton을 중지하고 검증기를 실행해도 된다.

## Mac에서 실행

Docker Desktop을 켠다. 아래 명령은 `127.0.0.1:8573`에만 접속을 허용하며, 최초 실행 시 GHCR에서 이미지를 내려받는다. 포트가 사용 중이면 `8573`을 `8695`로 바꾸고 브라우저에서도 같은 포트를 사용한다. 컨테이너가 종료되어도 `presenton-pdf-smoke-data` 볼륨에는 편집 상태가 남는다. 테스트용 볼륨에는 아래 합성 데이터만 넣는다.

```bash
docker run --detach --rm --name presenton-pdf-smoke \
  --publish 127.0.0.1:8573:80 \
  --volume presenton-pdf-smoke-data:/app_data \
  --env DISABLE_ANONYMOUS_TRACKING=true \
  --env PRESENTON_COMMUNITY_ENABLED=false \
  --env DISABLE_IMAGE_GENERATION=true \
  --env MEM0_ENABLED=false \
  ghcr.io/presenton/presenton@sha256:dd444e4384df0caeb7cb96a26bfa7543a12d2be19c83d661446b2087d09aed54
```

브라우저에서 `http://127.0.0.1:8573`을 연다. 응답이 없으면 `docker logs --tail 50 presenton-pdf-smoke`로 시작 로그를 확인한다. 첫 관리자 설정이 나오면 이 테스트 인스턴스 전용 계정을 만든다. 빈 프레젠테이션을 만들고 텍스트 상자로 아래 세 줄씩 입력한다. AI 생성 메뉴나 모델 제공자 키 없이 수동으로 편집한다.

| 페이지 | 제목 | 본문 첫 줄 | 본문 둘째 줄 |
|---|---|---|---|
| 1 | 업무 개선 검증 | 대상 24건 | 완료 18건 |
| 2 | 다음 단계 | 재검토 6건 | 완료율 75% |

PDF로 내보내 `~/Downloads/presenton-smoke.pdf`로 저장한다. Mac에서 Poppler가 없으면 Homebrew로 `brew install poppler`를 실행한다. Portfolio 저장소 루트에서 다음 두 명령을 실행한다.

```bash
uv run --no-project python -B -m unittest discover -s tools/presenton -v
uv run --no-project python -B tools/presenton/check_pdf.py "$HOME/Downloads/presenton-smoke.pdf"
```

`PASS`가 나오면 PDF를 열어 한글 네모 표시, 잘림, 텍스트 겹침, 두 슬라이드의 여백을 육안으로 확인한다. 검증기는 추출 가능한 문구와 수치를 판정하며, 글꼴과 배치의 시각적 품질은 육안 확인 결과를 기록한다. PDF는 저장소 밖에 보관한다. 테스트를 마쳤으면 `docker stop presenton-pdf-smoke`를 실행한다.

## 서버에서 PR 브랜치 검증

AWS 웹 Session Manager에서 Portfolio 체크아웃으로 이동한다. 먼저 `sudo git status --short`로 미커밋 작업이 없는지 확인한 뒤 진행한다.

```bash
sudo git fetch origin
sudo git switch --track origin/feat/presenton-pdf-smoke
sudo git rev-parse --short HEAD
```

이미 브랜치가 있으면 `sudo git switch feat/presenton-pdf-smoke` 후 `sudo git pull --ff-only`로 갱신한다. 검증기에 필요한 도구는 uv 또는 기존 uv 관리 Python과 Poppler의 `pdftotext`다. Mac에서 내보낸 합성 PDF를 기존 승인된 전송 경로로 옮겼다면, 위 검증 명령에 서버의 파일 경로를 넘겨 같은 결과를 확인할 수 있다. 사용자 소유의 기존 Presenton 인스턴스에서 PDF를 만들었다면 그 인스턴스의 이미지 버전도 함께 기록한다.

검증을 마치면 GitHub에서 PR을 병합한다. 서버의 로컬 브랜치는 병합 확인 후 아래 명령으로 정리한다. 스쿼시 병합으로 `branch -d`가 거부되면 브랜치의 변경이 병합 결과에 포함됐는지 확인하고 보존 여부를 결정한다.

```bash
sudo git switch main
sudo git pull --ff-only
sudo git branch -d feat/presenton-pdf-smoke
```

## 다음 Fargate 검증에 필요한 근거

- [Presenton v0.9.12-beta](https://github.com/presenton/presenton/tree/93b9dcf947f70ae107b779b51dd3c491e736748a)의 소스 라이선스는 Apache-2.0이다. 고정 이미지 인덱스에는 linux/amd64와 linux/arm64가 있다. Dockerfile에는 Noto CJK가 포함된다. 플랫폼별 시작과 내보내기는 각각 확인한다.
- agent-config 기준 커밋은 `13ae8193ea3cb7075e01a3447f8a76e9afc25f1b`다. 도구 발견 경로는 `shared/policies/resource-catalog.json`, 런타임 경로는 `infrastructure/runtime.json` 및 `gearbox/core/runtime_paths.py`, 파일 수명은 `gearbox/storage/lifecycle.py`와 `operations/runbooks/command-scoped-file-lifecycle.md`를 참조한다. 서버 설정은 `infrastructure/scripts/materialize-integration-env.sh`의 등록 기반 SSM 동기화 계약을 확인해야 한다. Portfolio 기준 커밋은 `c48e3ada6a1f17eaac9d5c085faa2a8ee87803a5`다.
- 첫 ECS 검증 전에 사용할 태스크 리비전, 인증된 접근 경로, 태스크 종료 기한, 아티팩트 수명, 실행 비용을 확인한다. 첫 태스크의 시작 시각, PDF 저장 시각, 종료 시각과 종료 상태를 기록하고 동일한 PDF 검증기를 실행한다. 외부 구조화 데이터 입력과 세션 복원은 별도 검증이 필요하다.
