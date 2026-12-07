# 심화 1 · 읽기 전용 MCP 연결

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../01-shared-approval/README.md)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전에 [기준 화면](../../learning-resources/ch03-agent-extensions/02-readonly-mcp/README.md#실행-화면)을 참고한다. 기준 앱의 코드는 실습 후 비교한다.

## 시작 조건과 준비

- **시작 조건** · 수동 승인과 대기 한도가 동작하고 대화별 읽기 전용 MCP 연결을 고를 수는 없다.
- **실습 준비** · OpenAI Docs 검색 도구만 선언하는 mcp.toml과 합성 검색 결과를 준비한다. 테스트는 로컬 fixture로 실행한다.
- **확인할 파일** · `tests/e2e/fixtures/mcp.toml`, `playwright.mcp.config.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

시작 조건도 점검해줘. 수동 승인과 대기 한도가 동작하고 대화별 읽기 전용 MCP 연결을 고를 수는 없다. 조건이 맞지 않으면 파일을 바꾸기 전에 누락된 기능과 확인 방법을 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. OpenAI Docs 검색 도구만 선언하는 mcp.toml과 합성 검색 결과를 준비한다. 테스트는 로컬 fixture로 실행한다. 확인할 파일은 `tests/e2e/fixtures/mcp.toml`, `playwright.mcp.config.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

현재 실습 폴더의 README.md와 AGENTS.md를 먼저 읽어줘. 기준 화면을 참고해 이 단원에서 바뀌는 배치와 조작을 Tauri 창에 반영하고 공통 UI는 유지해줘. 자동 검사는 실제 API 호출 없이 fixture와 임시 DB·합성 파일을 사용해줘. Lab 01의 실제 Agents API 실행 경로를 유지하고 이 단원의 실제 연결도 아래 범위대로 구현해줘. 화면은 구현 전 참고하고 기준 코드와 비교 패치는 실습 후에만 열어줘.

같은 실제 API Run에 등록된 읽기 전용 OpenAI Docs MCP만 연결하고 설정 확인·도구 호출·출처·빈 결과·실패·취소를 구분해줘.

설정에 등록한 읽기 전용 문서 MCP를 대화별 다음 Run에서 선택하게 해줘. fixture 작업 기록에 도구 호출·출처·빈 결과·실패를 구분해 보여줘.

완료 기준은 다음과 같아. 선택한 도구의 모의 검색 기록과 출처가 표시되고 취소·재접속에서 입력이 반복되지 않는다.

내가 다시 실행할 명령과 관찰 결과, 미확인 항목을 기록해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npm run test:types`, `npx playwright test --config playwright.mcp.config.ts --project=ko-900 --project=en-900`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. 읽기 전용 MCP 설정 확인, 호출, 출처 표시를 확인해줘.

자동 검사와 Tauri fixture가 통과한 뒤 백엔드에서 환경 변수 OPENAI_API_KEY 또는 현재 앱 루트의 .env.local을 사용할 수 있고 관련 권한이 있으면, fixture 백엔드를 종료하고 `uv run --project backend --locked python backend/src/mini_codex_backend/server.py`로 실제 백엔드를 시작해줘. 설치나 설정이 필요하면 이 단원의 준비와 실행 안내를 적용해줘. /api/health에서 mode가 agents이고 설정 오류가 없는지 확인한 뒤 Tauri에서 조작해줘. DB를 쓰는 단계는 fixture와 다른 임시 DB를 사용하고 재시작 검증에서는 같은 DB를 다시 열어줘. 실제 검증 한도는 Tauri 입력·계속·Steering을 합쳐 최대 1회, 실제 모드 시작 후 최대 5분이야. 실제 도구와 원격 Turn은 단원에 지정한 경로만 허용하고 실행 수를 따로 기록해줘. 더 낮은 단원별 한도를 우선하고 결과 불명·한도 도달·접근 오류이면 추가 전송하거나 재시도하지 마. 단원의 실제 모드용 TOML에 등록한 OpenAI Docs 검색만 선택하고 “OpenAI 공식 문서에서 Agents API Session의 역할을 찾아 출처와 함께 설명해줘.”를 보내 원격 설정, 검색과 출처 표시를 확인해줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · 선택한 도구의 모의 검색 기록과 출처가 표시되고 취소·재접속에서 입력이 반복되지 않는다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch03-agent-extensions/02-readonly-mcp/README.md)

## 이 폴더의 앱 실행

macOS·Linux 셸에서 Python 3.12 이상, Node.js 22.12 이상과 npm을 사용한다. fixture 실행에는 실제 API 키가 필요 없다. 이 폴더에서 두 터미널을 연다.

첫 번째 터미널에서 fixture 의존성을 설치하고, 임시 DB와 복사한 합성 폴더로 백엔드를 띄운다.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-fixture.txt
unset OPENAI_API_KEY
fixture_dir=$(mktemp -d)
cp -R examples/workspace/demo-api "$fixture_dir/demo-api"
python3 backend/src/mini_codex_backend/server.py --fixture \
  --config tests/e2e/fixtures/mcp.toml --sqlite-home "$fixture_dir/db" \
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

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 확인한다. 새 빈 대화의 도구 메뉴에서 **OpenAI Docs**를 선택하고 문서 검색을 요청한다. 완료 카드의 작업 과정에서 모의 검색과 출처를 확인한다. 이 등록과 검색은 로컬 fixture로 처리된다.

단계를 바꾸기 전에 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 복구를 실습할 때는 같은 임시 DB로 다시 시작한다.

### Tauri 실제 API 확인

복사용 프롬프트로 이 검증을 직접 실행한다. 실제 제출은 최대 1회, 실제 모드 시작 후 최대 5분이다. 대상 동작과 제출 수·관측된 원격 Turn 수를 구분해 기록한다.

실습 준비의 실제 모드 명령으로 백엔드를 시작하고 이번 단원에 필요한 설정만 사용한다. 실제 모드용 TOML에 아래 등록을 추가하고 해당 파일을 `--config`로 지정한다. Tauri에서 읽기 전용 도구 한 개를 선택하고 공개 문서 질문 한 건으로 원격 설정과 검색·출처를 확인한다.

```toml
[mcp_servers.openai_docs]
url = "https://developers.openai.com/mcp"
enabled = true
enabled_tools = ["search_openai_docs"]
```

## 자동 검사

앱 폴더에서 실행한다.

```sh
npm ci
npm test
npm run build
npm run test:types
```

브라우저 검사는 실습 서버를 종료한 뒤 실행한다. 이 폴더의 가상 환경과 fixture 의존성을 위 절차로 먼저 준비한다. Playwright가 백엔드와 프런트엔드를 시작한다.

```sh
. .venv/bin/activate
npx playwright install chromium
npx playwright test --config playwright.mcp.config.ts --project=ko-900 --project=en-900
```
