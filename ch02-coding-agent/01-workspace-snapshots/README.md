# 코딩 1 · 로컬 폴더와 스냅샷

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../../ch01-core/06-work-progress/README.md)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전에 [기준 화면](../../learning-resources/ch02-coding-agent/01-workspace-snapshots/README.md#실행-화면)을 참고한다. 기준 앱의 코드는 실습 후 비교한다.

## 시작 조건과 준비

- **시작 조건** · 프로젝트·대화가 저장되고 문서와 CSV Run을 열 수 있으며 로컬 폴더 연결은 없다.
- **실습 준비** · 가상 환경용 requirements-fixture.txt에 pathspec==0.12.1을 추가한다. 작은 합성 Python 프로젝트와 .gitignore·테스트를 준비하고 실행할 때 예제만 임시 폴더에 복사한다. `test:types`가 없으면 Playwright 설정과 테스트 파일을 포함하는 TypeScript 설정을 추가하고, `package.json`에서 그 설정으로 타입 검사를 실행하도록 정의한다. Playwright가 백엔드를 시작할 때도 fixture 패키지를 설치한 가상 환경의 Python을 사용한다.
- **확인할 파일** · `requirements-fixture.txt`, `examples/workspace/demo-api`, `tests/e2e/fixtures/empty.toml`, `playwright.workspace.config.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

시작 조건도 점검해줘. 프로젝트·대화가 저장되고 문서와 CSV Run을 열 수 있으며 로컬 폴더 연결은 없다. 조건이 맞지 않으면 파일을 바꾸기 전에 누락된 기능과 확인 방법을 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. 가상 환경용 requirements-fixture.txt에 pathspec==0.12.1을 추가한다. 작은 합성 Python 프로젝트와 .gitignore·테스트를 준비하고 실행할 때 예제만 임시 폴더에 복사한다. `test:types`가 없으면 Playwright 설정과 테스트 파일을 포함하는 TypeScript 설정을 추가하고, `package.json`에서 그 설정으로 타입 검사를 실행하도록 정의한다. Playwright가 백엔드를 시작할 때도 fixture 패키지를 설치한 가상 환경의 Python을 사용한다. 확인할 파일은 `requirements-fixture.txt`, `examples/workspace/demo-api`, `tests/e2e/fixtures/empty.toml`, `playwright.workspace.config.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

현재 실습 폴더의 README.md와 AGENTS.md를 먼저 읽어줘. 기준 화면을 참고해 이 단원에서 바뀌는 배치와 조작을 Tauri 창에 반영하고 공통 UI는 유지해줘. 자동 검사는 실제 API 호출 없이 fixture와 임시 DB·합성 파일을 사용해줘. Lab 01의 실제 Agents API 실행 경로를 유지하고 이 단원의 실제 연결도 아래 범위대로 구현해줘. 화면은 구현 전 참고하고 기준 코드와 비교 패치는 실습 후에만 열어줘.

이 단계의 폴더 연결·파일 범위·스냅샷은 로컬 기능으로 구현해줘. 기존 실제 채팅을 보존하고 원격 전송은 코딩 2에서 추가해줘.

프로젝트별로 합성 로컬 폴더를 연결하고 파일 범위를 검토하게 해줘. 무시 규칙과 제외 사유를 표시하고 사용자가 선택한 범위만 로컬 스냅샷으로 저장해줘.

완료 기준은 다음과 같아. 스냅샷에 검토한 파일만 포함되고, 작업 원본의 바이트는 그대로다.

내가 다시 실행할 명령과 관찰 결과, 미확인 항목을 기록해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npm run test:types`, `npx playwright test --config playwright.workspace.config.ts --project=ko-1160 --project=en-1160`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. 동봉 폴더 복사본을 연결하고 파일 범위를 검토한 뒤 스냅샷을 저장하고 다시 열어줘.

이 단원 검증은 Tauri fixture까지 실행해줘. 실제 모델 입력 한도는 0회이며 실제 API와 실제 Tauri 결과는 해당 없음으로 남겨줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · 스냅샷에 검토한 파일만 포함되고, 작업 원본의 바이트는 그대로다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch02-coding-agent/01-workspace-snapshots/README.md)

## 이 폴더의 앱 실행

macOS·Linux의 셸에서 Python 3.12 이상, Node.js 22.12 이상과 npm을 사용한다. 이 폴더에서 두 터미널을 연다. 실제 API 키는 필요 없다.

첫 번째 터미널에서 파일 범위 검사에 필요한 `pathspec`을 설치하고, 복사한 합성 폴더와 임시 DB로 백엔드를 띄운다.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-fixture.txt
unset OPENAI_API_KEY
fixture_dir=$(mktemp -d)
cp -R examples/workspace/demo-api "$fixture_dir/demo-api"
python3 backend/src/mini_codex_backend/server.py --fixture \
  --config tests/e2e/fixtures/empty.toml --sqlite-home "$fixture_dir/db" \
  --workspace-fixture-root "$fixture_dir/demo-api"
```

두 번째 터미널에서 `npm ci`로 의존성을 설치한 뒤, 확인할 화면을 하나 선택한다. 첫 번째 터미널의 fixture 백엔드는 계속 실행해 둔다.

**브라우저에서 실행**

```sh
npm run dev
```

**데스크톱 앱으로 실행**

Rust와 운영체제별 Tauri 빌드 도구를 준비한다. 브라우저 실습의 `npm run dev`가 실행 중이면 먼저 `Ctrl+C`로 종료한다. 아래 명령이 Vite와 Mini-Codex 데스크톱 창을 함께 시작한다.

```sh
npm run tauri -- dev
```

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 확인한다. 프로젝트 생성 대화상자에서 다음 방식으로 폴더를 연결한다. 브라우저에서는 **폴더 선택 · Fixture**를 누르고, 데스크톱에서는 **폴더 선택**으로 첫 터미널에서 복사한 `$fixture_dir/demo-api`를 지정한다. 프로젝트 생성 후 **파일 범위 검토 → 파일 목록 확인 → 스냅샷 확정**을 차례로 누르고 검토 창을 닫는다. 선택한 파일만 스냅샷에 담겼는지 확인한다. 이 단계에서는 파일 전송이나 코드 실행 없이 스냅샷을 저장한다.

다른 단계로 이동하기 전에 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 로컬 적용·복구의 대상은 위에서 복사한 예제 폴더다.

### Tauri 완료 확인

Tauri 폴더 선택기로 합성 프로젝트를 연결하고 선택한 파일만 저장되는지 확인한다. 이 단계의 스냅샷은 로컬에 저장한다.

## 자동 검사

처음 검사할 때는 위에서 Python 가상 환경과 fixture 패키지를 설치한다. 아래 명령은 앱 폴더에서 실행한다.

```sh
npm ci
npm test
npm run build
npm run test:types
```

브라우저 검사에서는 두 실습 서버를 종료한 뒤 이 폴더의 Python 환경을 활성화한다. Playwright가 테스트용 백엔드와 프런트엔드를 시작한다.

```sh
. .venv/bin/activate
npx playwright install chromium
npx playwright test --config playwright.workspace.config.ts --project=ko-1160 --project=en-1160
```
