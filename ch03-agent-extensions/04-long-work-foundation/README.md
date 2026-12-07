# Prep · 장기 작업 저장과 복구

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../03-skills/README.md)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전에 [기준 화면](../../learning-resources/ch03-agent-extensions/04-long-work-foundation/README.md#실행-화면)을 참고한다. 기준 앱의 코드는 실습 후 비교한다.

## 시작 조건과 준비

- **시작 조건** · MCP와 Skill을 선택할 수 있고 장기 작업 상태 카드와 동일 DB 복구 검증은 없다.
- **실습 준비** · 기존 SQLite와 합성 프로젝트를 사용한다. 상태 카드 fixture와 재시작용 격리 테스트를 준비한다. 독립 실행 사례에는 새 임시 DB를 사용한다. 재시작 검사는 같은 DB로 백엔드를 종료하고 다시 시작해 복구를 확인한다. 기존 실습 서버를 끈 뒤 순서대로 실행한다.
- **확인할 파일** · `tests/e2e/fixtures/empty.toml`, `playwright.foundation.config.ts`, `playwright.foundation-recovery.config.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

시작 조건도 점검해줘. MCP와 Skill을 선택할 수 있고 장기 작업 상태 카드와 동일 DB 복구 검증은 없다. 조건이 맞지 않으면 파일을 바꾸기 전에 누락된 기능과 확인 방법을 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. 기존 SQLite와 합성 프로젝트를 사용한다. 상태 카드 fixture와 재시작용 격리 테스트를 준비한다. 독립 실행 사례에는 새 임시 DB를 사용한다. 재시작 검사는 같은 DB로 백엔드를 종료하고 다시 시작해 복구를 확인한다. 기존 실습 서버를 끈 뒤 순서대로 실행한다. 확인할 파일은 `tests/e2e/fixtures/empty.toml`, `playwright.foundation.config.ts`, `playwright.foundation-recovery.config.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

현재 실습 폴더의 README.md와 AGENTS.md를 먼저 읽어줘. 기준 화면을 참고해 이 단원에서 바뀌는 배치와 조작을 Tauri 창에 반영하고 공통 UI는 유지해줘. 자동 검사는 실제 API 호출 없이 fixture와 임시 DB·합성 파일을 사용해줘. Lab 01의 실제 Agents API 실행 경로를 유지하고 이 단원의 실제 연결도 아래 범위대로 구현해줘. 화면은 구현 전 참고하고 기준 코드와 비교 패치는 실습 후에만 열어줘.

장기 작업의 저장·예약·복구 계약을 이후 실제 실행 경로에서 재사용하도록 해줘. 이번 Prep의 상태 카드·실패 주입·재시작은 fixture에서 확인해줘.

목표·실행 의도·예약·예산을 저장하고 같은 SQLite DB에서 복구할 수 있게 해줘. fixture 상태 카드로 일시정지, 취소, 마감, 재개 차단을 재현해줘.

상태·예약·기한이 재시작 후 유지되고 활성 또는 불명 실행이 있으면 다음 실행이 차단된다.

내가 다시 실행할 명령과 관찰 결과, 미확인 항목을 기록해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npm run test:types`, `npx playwright test --config playwright.foundation.config.ts --project=ko-900 --project=en-900`, `npx playwright test --config playwright.foundation-recovery.config.ts --project=ko-900 --project=en-900`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. 장기 작업 상태 카드, 예산 차단과 같은 임시 DB를 사용하는 백엔드 재시작 복구를 확인해줘.

이 단원 검증은 Tauri fixture까지 실행해줘. 실제 모델 입력 한도는 0회이며 실제 API와 실제 Tauri 결과는 해당 없음으로 남겨줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · 상태·예약·기한이 재시작 후 유지되고 활성 또는 불명 실행이 있으면 다음 실행이 차단된다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch03-agent-extensions/04-long-work-foundation/README.md)

## 이 폴더의 앱 실행

macOS·Linux 셸에서 Python 3.12 이상, Node.js 22.12 이상과 npm을 사용한다. 실제 API 키는 필요 없다. 이 폴더에서 두 터미널을 연다.

첫 번째 터미널에서 fixture 의존성을 설치하고, 임시 DB와 복사한 합성 폴더로 백엔드를 띄운다.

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

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 확인한다. 새 대화에서 **장기 작업 공통 기반** 카드의 fixture 시나리오를 선택한다. 마감·취소·사용량 불명 상태에서 다음 실행이 차단되는지 확인한다. 같은 임시 DB로 백엔드와 화면을 다시 열어 상태를 대조한다.

단계를 바꾸기 전에 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 복구를 실습할 때는 같은 임시 DB로 다시 시작한다.

### Tauri 완료 확인

이번 Prep은 Tauri fixture에서 상태 카드와 재시작을 검증한다. 이후 읽기 중심 위임 단원과 ‘목표 저장과 직접 이어가기’ 단원에서 이 저장 및 복구 계약을 실제 API에 연결한다.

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
npx playwright test --config playwright.foundation.config.ts --project=ko-900 --project=en-900
npx playwright test --config playwright.foundation-recovery.config.ts --project=ko-900 --project=en-900
```
