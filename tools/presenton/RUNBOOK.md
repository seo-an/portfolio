# Presenton 한국어 PDF 검증

이미 내보낸 PDF를 읽어 페이지 순서, 한글 문구, 수치가 보존됐는지 확인한다. 이 검증기는 `tools/presenton/`에서 독립적으로 실행한다. 필요한 입력은 합성 PDF 파일 하나이며, 별도 서비스 실행, Bhandara import, AWS 자격 증명은 필요 없다.

## Portfolio 공용 venv 확인

VS Code 터미널에서 Portfolio 저장소 루트를 연다. 로컬에서는 기존 Portfolio 공용 `.venv`를 사용한다. 공용 환경을 처음 만드는 경우에만 저장소 루트의 README에 있는 uv 초기 설정을 따른다.

```bash
.venv/bin/python -B -c 'from importlib.metadata import version; print(version("pypdf"))'
```

`pypdf`는 Hermes v0.23.0 공식 uv.lock의 `6.21.4`와 맞췄다. 로컬 공용 venv에 이 패키지가 없을 때만 아래 명령으로 추가한다. 기존 버전이 다르면 먼저 공용 환경의 버전 기준을 확인한다. 새 도구별 venv는 필요 없다.

```bash
uv pip install --python .venv/bin/python -r tools/presenton/requirements.txt
```

## PDF 준비와 로컬 검증

사용할 수 있는 기존 Presenton에서 빈 프레젠테이션을 만들고 아래 내용을 텍스트 상자로 입력한다. 수동 편집과 PDF 내보내기만 사용한다.

| 페이지 | 제목 | 본문 첫 줄 | 본문 둘째 줄 |
|---|---|---|---|
| 1 | 업무 개선 검증 | 대상 24건 | 완료 18건 |
| 2 | 다음 단계 | 재검토 6건 | 완료율 75% |

PDF를 `~/Downloads/presenton-smoke.pdf`로 저장한 뒤 저장소 루트에서 실행한다.

```bash
.venv/bin/python -B -m unittest discover -s tools/presenton -v
.venv/bin/python -B tools/presenton/check_pdf.py "$HOME/Downloads/presenton-smoke.pdf"
```

`PASS`가 나오면 PDF를 열어 한글 네모 표시, 잘림, 텍스트 겹침과 여백을 확인한다. 검증기는 추출 가능한 문구와 수치를 검사한다. 글꼴과 배치는 육안 확인 결과를 기록한다. PDF는 저장소 밖에 보관한다.

## Hermes에서 PR 브랜치 검증

AWS 웹 Session Manager에서 agent-config의 실제 `.external/portfolio` 체크아웃으로 이동한다. 먼저 `sudo git status --short`로 미커밋 작업이 없는지 확인한다.

```bash
sudo git fetch origin
sudo git switch --track origin/feat/presenton-pdf-smoke
sudo git rev-parse --short HEAD
```

이미 브랜치가 있으면 `sudo git switch feat/presenton-pdf-smoke` 후 `sudo git pull --ff-only`로 갱신한다. 기존 Hermes 실행 환경에서 공용 venv로 패키지와 테스트를 확인한다. 아래의 `docker exec`는 이미 운영 중인 Hermes 컨테이너에서 명령을 실행한다.

```bash
sudo docker exec hermes /opt/hermes/.venv/bin/python -B \
  -c 'from importlib.metadata import version; print(version("pypdf"))'
sudo docker exec -w /opt/agent-config/.external/portfolio hermes \
  /opt/hermes/.venv/bin/python -B -m unittest discover -s tools/presenton -v
```

서버 venv에서 `pypdf`를 찾을 수 없거나 버전이 다르면 운영 컨테이너의 공용 환경을 변경하기 전에 배포 버전과 활성화된 Hermes 의존성을 확인한다. 검증 스크립트는 Hermes에서 읽을 수 있는 합성 PDF 경로를 인자로 받는다. 운영에서 파일을 사용할 때는 기존 파일 접근 및 수명 계약을 따른다. 이 PR의 진입점은 운영자가 실행하는 CLI이며, Hermes 도구 목록 등록은 별도 통합 작업이다.

검증 뒤 GitHub에서 PR을 병합한다. 서버 브랜치는 병합 확인 후 정리한다. 스쿼시 병합으로 `branch -d`가 거부되면 병합 결과에 변경이 포함됐는지 확인하고 보존 여부를 결정한다.

```bash
sudo git switch main
sudo git pull --ff-only
sudo git branch -d feat/presenton-pdf-smoke
```

## 다음 Fargate 검증에 필요한 근거

- [Presenton v0.9.12-beta](https://github.com/presenton/presenton/tree/93b9dcf947f70ae107b779b51dd3c491e736748a)의 소스 라이선스는 Apache-2.0이다. 고정 이미지 인덱스에는 linux/amd64와 linux/arm64가 있다. Dockerfile에는 Noto CJK가 포함된다. 플랫폼별 시작과 내보내기는 각각 확인한다.
- agent-config 기준 커밋은 `13ae8193ea3cb7075e01a3447f8a76e9afc25f1b`다. 도구 발견 경로는 `shared/policies/resource-catalog.json`, 런타임 경로는 `infrastructure/runtime.json` 및 `gearbox/core/runtime_paths.py`, 파일 수명은 `gearbox/storage/lifecycle.py`와 `operations/runbooks/command-scoped-file-lifecycle.md`를 참조한다. 서버 설정은 `infrastructure/scripts/materialize-integration-env.sh`의 등록 기반 SSM 동기화 계약을 확인해야 한다. Portfolio 기준 커밋은 `c48e3ada6a1f17eaac9d5c085faa2a8ee87803a5`다.
- 첫 ECS 검증 전에 사용할 태스크 리비전, 인증된 접근 경로, 태스크 종료 기한, 아티팩트 수명, 실행 비용을 확인한다. 첫 태스크의 시작 시각, PDF 저장 시각, 종료 시각과 종료 상태를 기록하고 동일한 PDF 검증기를 실행한다. 외부 구조화 데이터 입력과 세션 복원은 별도 검증이 필요하다.
