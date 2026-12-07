# Lab 01 · 스트리밍 채팅

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../00-starter/)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전 [기준 화면](../../learning-resources/ch01-core/01-streaming-chat/README.md#실행-화면)에서 공통 시작점의 어두운 테마, 좌측 패널, 대화 스크롤과 고정 입력창을 확인한다. 기준 앱의 코드는 실습 후 비교한다.

## 시작 조건과 준비

- **시작 조건** · 고정 Markdown 답변이 한 번에 표시되고 중단 버튼과 Run ID는 없다.
- **실습 준비** · Playwright와 Node 타입을 개발 의존성에 추가하고 npm 잠금 파일도 갱신한다. 브라우저 검사를 처음 실행하거나 Playwright를 갱신했다면 해당 버전의 Chromium을 준비한다. 빈 fixture 설정과 스트리밍·재접속 테스트를 같은 폴더에 준비한다.
- **확인할 파일** · `backend/pyproject.toml`, `backend/uv.lock`, 백엔드의 실제 실행 어댑터 및 `package.json`, `package-lock.json`, `tests/e2e/fixtures/empty.toml`, `playwright.config.ts`, `playwright.lifecycle.config.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

처음 시작한 앱은 고정 Markdown 답변이 한 번에 표시되고 중단 버튼과 Run ID가 없는지 점검해줘. 이미 fixture 스트리밍이나 후속 단원을 구현했다면 UI, SQLite, 기존 테스트를 보존하고 실제 실행에 필요한 누락만 확인해줘. 그 외 시작 조건 불일치는 파일을 바꾸기 전에 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. Playwright와 Node 타입을 개발 의존성에 추가하고 npm 잠금 파일도 갱신한다. 브라우저 검사를 처음 실행하거나 Playwright를 갱신했다면 해당 버전의 Chromium을 준비한다. 빈 fixture 설정과 스트리밍·재접속 테스트를 같은 폴더에 준비한다. 확인할 파일은 `package.json`, `package-lock.json`, `tests/e2e/fixtures/empty.toml`(빈 파일), `playwright.config.ts`, `playwright.lifecycle.config.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

기준 화면을 먼저 참고해 공통 시작점의 어두운 배경·사이드바·입력 상자와 파란 보내기 버튼을 유지해줘. 고정 입력창의 배치와 대화 스크롤 경계를 유지하고, 스트리밍 상태와 오류도 어두운 배경에서 읽을 수 있게 해줘. 구현 중에는 가이드의 기준 화면이나 내가 제공한 이미지를 볼 수 있어. 기준 앱의 소스와 비교 패치는 실습 후에만 열어줘.

같은 앱에 실제 OpenAI Agents API와 키 없는 fixture의 두 실행 경로를 만들어줘. 호환되는 OpenAI Python SDK를 backend/pyproject.toml에 고정하고 uv 잠금 파일을 생성해줘. 환경 변수 OPENAI_API_KEY를 우선하고 없으면 개인 앱 루트의 .env.local을 읽어줘. 키는 백엔드에서만 사용하고, 누락·인증·접근·설정 오류를 표시하며 고정 응답으로 자동 전환하지 마. /api/health에서 mode와 설정 오류를 확인할 수 있게 해줘.

실제 모드에서는 첫 질문으로 관리형 Session을 생성해 응답을 스트리밍해줘. 같은 Conversation의 후속 질문을 동일 Session의 새 Turn에 제출해줘. Session과 Turn ID를 앱 Run에 연결하고, 실제 이벤트로 부분·최종 Markdown과 상태를 갱신해줘. 재접속 시 이미 받은 응답을 복원하고 입력을 다시 전송하지 마. 중단은 해당 원격 Turn에 전달하고, 원격 상태가 확정되지 않은 경우 확인 중 또는 결과 불명으로 표시해줘.

변경할 부분과 검증 기준을 짧게 정리해줘.

여러 요청이 이어지는 Conversation과 요청별 Run에 각각 ID를 부여하고, 메모리에 실행과 부분 답변을 보관해줘. 실행 시작·조회·구독·중단 경로를 만들고 고정 응답 조각이 순서대로 하나의 Markdown 답변에 추가되게 해줘. 새로고침은 구독을 다시 연결하고, 중단 버튼은 해당 Run을 취소하도록 해줘. 완료·실패·중단을 표시하고 재접속 시 같은 Run과 답변을 중복 없이 복원해줘. 반복 제출에서 같은 요청 ID는 같은 Run을 반환하도록 해줘. fixture에서 /markdown-slow, /markdown-stop, /fixture-error로 재현할 수 있게 해줘. 기존 입력 검증, 루프백·Origin 제한, 한영 UI와 고정된 왼쪽 패널·입력창을 유지해줘. config.toml에서 model과 mini_codex.request_timeout_seconds를 읽어줘. 설정 파일이 없으면 기본값을 쓰고, 잘못된 값은 실행 전에 오류로 표시해줘.

키 없는 브라우저 fixture에서 스트리밍 도중 새로고침, 중단 직후 새로고침, 실패 뒤 후속 질문, 같은 요청 ID 재제출, 한·영 전환 후 대화 유지, 그리고 설정 파일 누락과 잘못된 값 처리를 확인해줘. 실행 명령을 바꿨다면 구현 후 명령도 적고, 관찰 결과와 미확인 항목을 기록해줘.

SQLite 저장과 백엔드 재시작 후 복원은 Lab 02 범위야.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npx playwright test --config playwright.config.ts`, `npx playwright test --config playwright.lifecycle.config.ts`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. /markdown-slow와 /markdown-stop으로 부분 답변, 중단, 재접속을 확인해줘.

자동 검사와 Tauri fixture가 통과한 뒤 백엔드에서 환경 변수 OPENAI_API_KEY 또는 현재 앱 루트의 .env.local을 사용할 수 있고 관련 권한이 있으면, fixture 백엔드를 종료하고 `uv run --project backend --locked python backend/src/mini_codex_backend/server.py`로 실제 백엔드를 시작해줘. 설치나 설정이 필요하면 이 단원의 준비와 실행 안내를 적용해줘. /api/health에서 mode가 agents이고 설정 오류가 없는지 확인한 뒤 Tauri에서 조작해줘. DB를 쓰는 단계는 fixture와 다른 임시 DB를 사용하고 재시작 검증에서는 같은 DB를 다시 열어줘. 실제 검증 한도는 Tauri 입력·계속·Steering을 합쳐 최대 2회, 실제 모드 시작 후 최대 5분이야. 실제 도구와 원격 Turn은 단원에 지정한 경로만 허용하고 실행 수를 따로 기록해줘. 더 낮은 단원별 한도를 우선하고 결과 불명·한도 도달·접근 오류이면 추가 전송하거나 재시도하지 마. “이 대화의 별칭을 초록별로 기억해줘. 별칭을 포함해 한 문장으로 답해줘.”와 “앞서 정한 별칭만 알려줘.”를 같은 대화에 순서대로 보내줘. 완료 전 부분 답변, 후속 답변의 초록별, 동일 Session의 서로 다른 Turn 두 개, 앱 재실행 뒤 중복 없는 두 답변을 확인해줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · fixture에서 스트리밍·중단·실패·재접속·중복 방지와 잘못된 TOML 오류를 검사한다. Tauri 실제 모드에서 첫 질문의 스트리밍과 동일 Session의 서로 다른 Turn 두 개를 확인하고, 화면 재접속 후 Run이나 답변이 중복되지 않는지 기록한다. 실제 접근이 없으면 fixture 결과와 실제 API 미검증을 구분한다.

실습 후 개인 작업 폴더의 소스·테스트·설정을 이 폴더와 비교한다. [챕터 목차](../README.md)에 폴더 비교 명령과 다음 단계가 있다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch01-core/01-streaming-chat/README.md)

## 이 폴더의 앱 실행

Python 3.12 이상, uv, Node.js 22.12 이상과 npm, Tauri 빌드 도구를 준비한다. 개인 앱 폴더에서 두 터미널을 연다.

첫 번째 터미널에서 먼저 키 없는 fixture 백엔드를 시작한다.

```sh
python3 backend/src/mini_codex_backend/server.py --fixture --config tests/e2e/fixtures/empty.toml
```

fixture 확인을 마친 뒤에는 첫 터미널의 백엔드를 종료하고 실제 모드로 바꾼다. 백엔드에 `OPENAI_API_KEY`를 설정하거나 앱 루트의 `.env.local`을 사용한다. 사용할 수 있는 모델은 `~/.mini-codex/config.toml`에 설정한다.

```sh
uv sync --project backend
uv run --project backend --locked python backend/src/mini_codex_backend/server.py
```

별도 터미널에서 상태를 조회한다.

```sh
curl --fail --silent --show-error http://127.0.0.1:8765/api/health
```

실제 검증 전에 `mode`가 `agents`이고 설정 오류가 없는지 확인한다. 이후에도 Tauri 창을 열기 전에 확인할 모드의 백엔드를 하나만 실행한다.

두 번째 터미널에서 `npm ci`로 의존성을 설치한다. 반복 확인은 브라우저에서 할 수 있으며 완료 확인은 Tauri 창에서 한다.

**브라우저에서 실행**

```sh
npm run dev
```

**데스크톱 앱으로 실행**

Rust와 운영체제별 Tauri 빌드 도구를 준비한다. 브라우저 실습의 `npm run dev`가 실행 중이면 먼저 `Ctrl+C`로 종료한다. 아래 명령이 Vite와 Mini-Codex 데스크톱 창을 함께 시작한다.

```sh
npm run tauri -- dev
```

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 확인한다. `/markdown-slow`를 보내고, 브라우저에서는 부분 답변이 표시될 때 새로고침한다. 데스크톱에서는 백엔드를 켜 둔 채 Tauri 앱을 다시 열어 재접속을 확인한다. 같은 Run의 답변이 한 건으로 유지된다. `/markdown-stop`은 중단 후 같은 부분 답변이 유지된다.

### Tauri 실제 API 확인

복사용 프롬프트로 이 검증을 직접 실행한다. 실제 제출은 최대 2회, 실제 모드 시작 후 최대 5분이다. 대상 동작과 제출 수·관측된 원격 Turn 수를 구분해 기록한다.

1. 실제 모드 백엔드를 켜고 Mini-Codex 창에서 **새 대화**를 시작한다. 모드를 바꾸면 메모리에 있던 fixture 대화는 이어지지 않는다. `이 대화의 별칭을 초록별로 기억해줘. 별칭을 포함해 한 문장으로 답해줘.`를 보내 답변이 스트리밍되고 완료되는지 확인한다.
2. 같은 대화에서 `앞서 정한 별칭만 알려줘.`를 보낸다. 대화 상태 조회 `GET /api/conversations/<대화 ID>`의 두 Run에서 `session_id`가 같고 `turn_id`가 서로 다른지 확인한다. 답변과 상태를 확인하고, 백엔드를 켜 둔 채 데스크톱 창을 다시 열어 두 답변이 중복 표시되지 않는지 본다.
3. 입력은 이 설명의 두 건만 사용한다. 중단과 오류 경계는 먼저 fixture에서 확인한다. 검증 결과에는 실행 모드, 관계를 확인한 ID, 재접속 결과 및 미확인 항목을 남긴다.

다음 앱을 열기 전에 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 기본 포트는 백엔드 8765와 프런트엔드 1420이다.

## 자동 검사

```sh
npm test
npm run build
```

처음 브라우저 검사를 실행하거나 Playwright를 갱신한 뒤에는 Playwright가 요구하는 Chromium을 설치한다. 테스트 설정에서 서버를 띄우므로 수동 실행 중인 두 서버는 먼저 종료한다.

```sh
npx playwright install chromium
npx playwright test --config playwright.config.ts
npx playwright test --config playwright.lifecycle.config.ts
```
