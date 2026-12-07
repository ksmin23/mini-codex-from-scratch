# 심화 4 · 목표 저장과 직접 이어가기

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../05-readonly-delegation/README.md)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전에 [기준 화면](../../learning-resources/ch03-agent-extensions/06-persistent-goals/README.md#실행-화면)을 참고한다. 기준 앱의 코드는 실습 후 비교한다. [실제 Tauri·마무리 1 연속 실습 기록](../../learning-resources/goal-continuation-verification.md)

## 시작 조건과 준비

- **시작 조건** · 읽기 위임이 동작하고 목표를 저장해 사용자가 다음 단계로 계속하는 화면은 없다.
- **실습 준비** · 기존 SQLite·MCP fixture에 두 단계 목표와 예산 차단 사례를 준비한다.
- **확인할 파일** · `tests/e2e/fixtures/mcp.toml`, `playwright.goals.config.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

시작 조건도 점검해줘. 읽기 위임이 동작하고 목표를 저장해 사용자가 다음 단계로 계속하는 화면은 없다. 조건이 맞지 않으면 파일을 바꾸기 전에 누락된 기능과 확인 방법을 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. 기존 SQLite·MCP fixture에 두 단계 목표와 예산 차단 사례를 준비한다. 확인할 파일은 `tests/e2e/fixtures/mcp.toml`, `playwright.goals.config.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

현재 실습 폴더의 README.md와 AGENTS.md를 먼저 읽어줘. 기준 화면을 참고해 이 단원에서 바뀌는 배치와 조작을 Tauri 창에 반영하고 공통 UI는 유지해줘. 자동 검사는 실제 API 호출 없이 fixture와 임시 DB·합성 파일을 사용해줘. Lab 01의 실제 Agents API 실행 경로를 유지하고 이 단원의 실제 연결도 아래 범위대로 구현해줘. 화면은 구현 전 참고하고 기준 코드와 비교 패치는 실습 후에만 열어줘.

실제 읽기 전용 경로에서 사용자가 직접 요청한 다음 단계를 동일 Session의 다음 Turn으로 보내고 결과나 사용량이 불명하거나 예산을 넘으면 차단해줘.

빈 대화에서 목표·완료 기준·제약·예산을 저장해줘. 실행 도구를 읽기 전용 OpenAI Docs로 제한해줘. 첫 단계 이후 사용자가 다음 단계를 명시적으로 실행하도록 하고 같은 Session의 두 단계와 복구를 검증해줘. 결과 불명·사용량 누락·한도 초과는 후속 실행을 차단하고 목표 자동 이어가기를 꺼 둬.

완료 기준은 다음과 같아. 재시작 후 저장한 목표가 복구되고 자동 입력은 추가되지 않는다. 사용자가 다음 단계 실행을 눌러야 같은 Session에서 이어가고 목표를 완료할 수 있다. 결과·사용량 미확인 또는 한도 초과 시 후속 제출은 차단된다.

내가 다시 실행할 명령과 관찰 결과, 미확인 항목을 기록해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npm run test:types`, `npx playwright test --config playwright.goals.config.ts --project=ko-900 --project=en-900`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. 목표 저장, 다음 단계 직접 실행, 재시작 복구와 예산 초과 시 차단을 확인하고 목표 자동 이어가기가 꺼져 있는지 확인해줘.

자동 검사와 Tauri fixture가 통과한 뒤 백엔드에서 환경 변수 OPENAI_API_KEY 또는 현재 앱 루트의 .env.local을 사용할 수 있고 관련 권한이 있으면 실제 검증을 진행해줘. Tauri 창을 조작할 수 있는지 먼저 확인하고, 창을 유지한 채 fixture 백엔드를 종료해줘.

실제 검증용 임시 폴더에 전용 config.toml과 새 SQLite DB 경로를 준비해줘. TOML의 [mini_codex.compaction]에는 async = false를 명시해줘. [mini_codex.budget]에는 run_timeout_seconds = 110, run_token_limit = 120000, session_token_limit = 120000, session_spend_limit_cents = 50, max_session_inputs = 2를 설정해줘. [mcp_servers.openai_docs]에는 url = "https://developers.openai.com/mcp", enabled = true, enabled_tools = ["search_openai_docs"]를 설정해줘. 공통 압축 기본값과 fixture 설정은 유지해줘.

uv run --project backend --locked python backend/src/mini_codex_backend/server.py에 --config와 --sqlite-home을 전달해 실제 백엔드를 시작해줘. /api/health에서 mode가 agents이고 설정 오류가 없는지 확인한 뒤 Tauri에서 새 대화를 열어줘. 실제 검증 한도는 Tauri 입력·계속·Steering을 합쳐 최대 2회, 실제 모드 시작 후 최대 5분이야. “OpenAI 공식 문서에서 Agents API Session과 Turn의 역할을 두 단계로 확인해줘.”를 목표로 사용해줘. 첫 단계는 한 번만 실행하고 Steering은 이 검증에서 사용하지 마.

Session 생성 이벤트에서 async = false가 확인됐는지 기록하고, 첫 Turn의 완료·공식 출처·사용량을 확인한 뒤에만 다음 단계 실행을 한 번 눌러줘. 동일 Session에 서로 다른 완료 Turn 두 개가 있고 두 번째 Turn의 출처와 사용량이 확인되면 목표 완료로 확인을 눌러줘. 실제 모델 입력·관측 토큰·API에서 확인한 지출 제한을 기록하고, 실제 지출 값이 없으면 미확인으로 남겨줘. 설정 또는 결과 불명·사용량 누락·한도 도달·접근 오류 시 후속 입력이나 재시도를 차단하고 목표 자동 이어가기를 꺼 둬.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · 재시작 후 저장한 목표가 복구되고 자동 입력은 추가되지 않는다. 사용자가 다음 단계 실행을 눌러야 같은 Session에서 이어가고 목표를 완료할 수 있다. 결과·사용량 미확인 또는 한도 초과 시 후속 제출은 차단된다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch03-agent-extensions/06-persistent-goals/README.md)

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

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 확인한다. 새 빈 대화에서 **목표 시작**을 눌러 문서 비교 목표와 완료 기준을 저장한다. **목표 실행**으로 첫 단계를 실행한다. 브라우저를 새로고침하거나 백엔드를 켜 둔 채 데스크톱 앱을 다시 연다. 자동으로 Run이 추가되지 않는 상태에서 **다음 단계 실행**을 직접 누른다. 두 번째 Run이 같은 Session에서 끝나면 **목표 완료로 확인**을 누른다. 목표 자동 이어가기는 비활성이다.

단계를 바꾸기 전에 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 복구를 실습할 때는 같은 임시 DB로 다시 시작한다.

### Tauri 실제 API 확인

복사용 프롬프트로 이 검증을 직접 실행한다. 실제 제출은 최대 2회, 실제 모드 시작 후 최대 5분이다. 대상 동작과 제출 수·관측된 원격 Turn 수를 구분해 기록한다.

검증 시간을 시작하기 전에 Tauri 창을 조작할 수 있는지 확인한다. 창을 유지한 채 fixture 백엔드를 종료하고, 개인 앱 폴더에서 실제 검증용 TOML과 새 DB 경로를 준비한다. 이 단원의 읽기 전용 Session 생성 응답에서 `async = false`가 관측됐고, `true`를 요청하면 앱이 설정 불일치를 감지해 Turn을 취소한 사례가 있었다. 검증용 TOML에만 `false`를 지정한다.

```sh
live_dir=$(mktemp -d)
cat > "$live_dir/config.toml" <<'TOML'
[mini_codex.compaction]
async = false

[mini_codex.budget]
run_timeout_seconds = 110
run_token_limit = 120000
session_token_limit = 120000
session_spend_limit_cents = 50
max_session_inputs = 2

[mcp_servers.openai_docs]
url = "https://developers.openai.com/mcp"
enabled = true
enabled_tools = ["search_openai_docs"]
TOML

uv run --project backend --locked python backend/src/mini_codex_backend/server.py \
  --config "$live_dir/config.toml" --sqlite-home "$live_dir/db"
```

`/api/health`에서 `mode=agents`와 설정 오류 없음이 확인되면 Tauri의 새 대화에서 공개 문서 목표를 저장하고 첫 단계를 실행한다. 압축 설정이 `false`로 확인되고 첫 Turn이 완료되어 공식 출처와 사용량이 표시될 때만 **다음 단계 실행**을 한 번 누른다. 동일 Session의 서로 다른 완료 Turn 두 개와 사용량을 기록한 뒤 **목표 완료로 확인**을 누른다. 결과·설정·사용량이 불명확하거나 한도에 도달하면 후속 제출을 멈춘다. 실제 모드에서 목표 자동 이어가기는 꺼져 있다.

마무리 1을 이어서 실습하기 전에 실제 백엔드를 종료한다. 같은 개인 앱 폴더를 계속 사용하고, 마무리 1의 실행은 별도 임시 DB를 사용하는 fixture에서 진행한다.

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
npx playwright test --config playwright.goals.config.ts --project=ko-900 --project=en-900
```
