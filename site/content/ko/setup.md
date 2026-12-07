# 실습 준비

이 과정의 최종 산출물은 OpenAI Agents API에 연결되는 Tauri 데스크톱 앱입니다. Git, Python 3.12 이상, uv, Node.js 22.12 이상과 npm, Rust 및 운영체제별 [Tauri 빌드 도구](desktop.md)가 필요합니다. 명령은 macOS·Linux 셸 기준입니다.

공통 시작점에서는 키 없이 fixture로 어두운 테마의 사이드바, 대화 영역과 입력 상자를 확인합니다. 이 테마를 다음 단원에서도 이어 쓰고, 각 단원의 기준 화면에서 이번에 추가되는 조작을 비교합니다. Lab 01부터 실제 API 실행 경로와 fixture 경로를 같은 앱에 구현합니다. 복사한 프롬프트로 Codex가 키 없는 fixture 자동 검사와 Tauri 창 검증을 직접 실행합니다. 실제 API 확인이 지정된 17개 단원은 필요한 키와 권한이 있을 때 같은 프롬프트에서 실제 Tauri 검증까지 진행합니다.

```sh
git clone --branch main https://github.com/ksmin23/mini-codex-from-scratch.git
cd mini-codex-from-scratch
```

## 처음부터 시작

저장소 루트에서 공통 시작점 폴더를 개인 작업 폴더로 한 번 복사합니다. 아래 경로가 이미 존재하면 새 이름을 지정합니다.

```sh
practice_dir="$HOME/mini-codex-practice"
mkdir "$practice_dir" &&
  cp -R ch01-core/00-starter "$practice_dir/app" &&
  cd "$practice_dir/app"
```

1. Codex에서 이 개인 작업 폴더를 열고 공통 시작점의 동작을 확인합니다.
2. 공통 시작점을 포함한 21개 단원을 같은 폴더에서 순서대로 진행합니다. 현재 단원의 **시작 조건과 준비**를 읽고, 현재 단원의 프롬프트를 붙여 넣어 기능·설정·검사를 추가합니다. Prep도 직접 구현합니다.
3. 구현 전에 단원의 **기준 화면**을 열어 배치, 주요 버튼, 패널과 상태 표시를 확인합니다. 이미지나 링크를 Codex 프롬프트와 함께 제공합니다. 화면은 이 단원까지의 변경을 비교할 때 사용합니다.
4. Codex가 해당 단원의 자동 검사와 Tauri 조작을 끝내고 남긴 결과를 읽습니다. 창을 제어할 수 없었다면 Tauri 결과는 미실행으로 남습니다.
5. 실습을 마치면 **기준 앱과 원본 안내**를 열어 코드와 테스트를 비교합니다. 다음 장에서도 작업하던 폴더를 계속 사용합니다.

(live-agents-setup)=
## 실제 Agents API 실행 준비

API 호출 권한이 있는 프로젝트의 `OPENAI_API_KEY`를 백엔드 환경에 설정합니다. 환경 변수가 없으면 개인 앱 루트의 `.env.local`을 읽도록 구현합니다. 키를 프롬프트, 프런트엔드, 로그, 테스트 기록 또는 Git에 넣지 않습니다. 실제 모드에서 키나 접근 권한이 없으면 오류를 표시하고, fixture 테스트 결과와 **실제 API 검증 미실행**을 따로 기록합니다.

Lab 01 이후 실제 모드에서는 개인 앱 루트에서 아래와 같이 백엔드를 시작합니다. 처음이거나 Python 의존성이 변경됐다면 `uv sync`로 설치하고, 이후에는 잠금 파일을 기준으로 실행합니다. 사용할 수 있는 모델을 `~/.mini-codex/config.toml`의 `model`에 지정합니다.

```sh
uv sync --project backend
uv run --project backend --locked python backend/src/mini_codex_backend/server.py
```

Lab 02 이후에는 위 실행 명령에 `--sqlite-home <실제 검증용 DB 디렉터리>`를 추가해 fixture DB와 분리합니다. 실제 도구가 필요한 경우 단원 안내대로 전용 TOML을 만들고 `--config <설정 경로>`를 추가합니다. 테스트용 TOML이나 `--workspace-fixture-root`, `--goal-auto-fixture`는 해당 fixture 절차에서 사용합니다. 포트가 같으므로 두 모드의 백엔드는 번갈아 실행합니다. [심화 4 · 목표 저장과 직접 이어가기](ch03-06-persistent-goals.md)의 **Tauri 실제 API 확인**에서는 전용 TOML의 `[mini_codex.compaction]`에 `async = false`를 지정합니다. 마무리 1로 이어갈 때는 같은 개인 앱 폴더에서 별도 임시 DB를 사용하는 fixture로 전환합니다.

자동 테스트와 데스크톱 fixture 검사를 통과하면, Codex가 실제 API 확인 대상 단원에서 프롬프트에 정해진 예제 입력과 호출·시간 한도 안에서 실제 Tauri 검증을 직접 실행합니다. 결과 불명, 접근 오류 또는 한도 도달 시 추가 제출을 멈춥니다. 실제 모드 구성 확인만으로 실제 호출을 통과 처리할 수 없습니다. 공통 시작점, 코딩 1 로컬 폴더·스냅샷, ‘Prep · 장기 작업 저장과 복구’, ‘마무리 1 · 목표 자동 이어가기 (검증 전용)’ 단원은 Tauri fixture로 확인하고 실제 API는 해당 없음으로 기록합니다.

Codex는 개인 작업 폴더의 README에 fixture 자동 검사, Tauri fixture, 실제 API와 실제 Tauri 결과를 구분해 명령과 관찰한 증거를 기록합니다. 결과는 통과·실패·미실행·해당 없음으로 기록하며, 키 또는 권한 부족, 창 실행·제어 차단은 구체적인 미실행 사유를 남깁니다.

## 이전 가이드로 fixture 실습을 진행했다면

기존 개인 앱 폴더를 계속 사용합니다. Lab 01의 최신 프롬프트로 실제 API 실행 경로가 있는지 먼저 점검하고, 이미 만든 UI·SQLite·fixture 자동 검사는 보존합니다. 실제 채팅이 연결되면 이미 진행한 단원의 **Tauri 실제 API 확인**을 앞에서부터 적용해 원격 연결을 보완합니다.

## 중간 단원부터 시작

이전 단원을 건너뛰고 시작할 때는 선택한 단원의 **시작 폴더**, 즉 직전 단계 완료 폴더를 새 개인 작업 폴더에 한 번 복사합니다. 예를 들어 코딩 1부터 직접 구현하려면 저장소 루트에서 실행합니다. 같은 이름의 개인 작업 폴더가 있으면 새 경로를 지정합니다.

```sh
practice_dir="$HOME/mini-codex-practice-06-work-progress"
mkdir "$practice_dir" &&
  cp -R ch01-core/06-work-progress "$practice_dir/app" &&
  cd "$practice_dir/app"
```

선택한 단원의 시작 조건을 확인한 뒤 같은 개인 폴더에서 계속 진행합니다. 실습용 Python 가상 환경, 새 합성 입력, 설정 파일은 필요한 단원에서 추가합니다. 폴더에서 오래된 README를 열었다면 현재 실습 안내의 프롬프트와 실행 명령을 사용합니다.

같은 포트를 쓰는 앱을 이미 띄웠다면 두 실습 서버를 종료한 뒤 새 단원을 실행합니다. 기본 포트는 백엔드 `8765`와 프런트엔드 `1420`입니다. 폴더·패치 실습에는 동봉 예제를 복사해서 사용합니다.

네이티브 창에서 실습하려면 [데스크톱 앱 실행](desktop.md)에서 필요한 빌드 도구와 두 터미널의 실행 순서를 확인합니다.
