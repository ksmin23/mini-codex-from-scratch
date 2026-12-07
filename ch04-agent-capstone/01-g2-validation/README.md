# 마무리 1 · 목표 자동 이어가기 (검증 전용)

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../../ch03-agent-extensions/06-persistent-goals/README.md)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전에 [기준 화면](../../learning-resources/ch04-agent-capstone/01-g2-validation/README.md#실행-화면)을 참고한다. 기준 앱의 코드는 실습 후 비교한다. [심화 4 실제 Tauri·마무리 1 연속 실습 기록](../../learning-resources/goal-continuation-verification.md)

## 시작 조건과 준비

- **시작 조건** · 직전 단원에서는 사용자가 다음 단계 실행을 눌러야 저장한 목표를 이어가며 자동 이어가기 허용 옵션은 없다.
- **실습 준비** · 기본 fixture와 별도 임시 DB를 쓰는 자동 후속 fixture를 구분하고 허용·철회·복구를 검사한다. 심화 4의 실제 서버나 기본 fixture가 실행 중이면 먼저 종료한다. Playwright 검사에서 전용 백엔드에 `--goal-auto-fixture`를 명시한다. 재시작 케이스에서만 같은 DB를 다시 사용한다.
- **확인할 파일** · `tests/e2e/fixtures/mcp.toml`, `playwright.g2.config.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

시작 조건도 점검해줘. 직전 단원에서는 사용자가 다음 단계 실행을 눌러야 저장한 목표를 이어가며 자동 이어가기 허용 옵션은 없다. 조건이 맞지 않으면 파일을 바꾸기 전에 누락된 기능과 확인 방법을 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. 기본 fixture와 별도 임시 DB를 쓰는 자동 후속 fixture를 구분하고 허용·철회·복구를 검사한다. 심화 4의 실제 서버나 기본 fixture가 실행 중이면 먼저 종료한다. Playwright 검사에서 전용 백엔드에 `--goal-auto-fixture`를 명시한다. 재시작 케이스에서만 같은 DB를 다시 사용한다. 확인할 파일은 `tests/e2e/fixtures/mcp.toml`, `playwright.g2.config.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

현재 실습 폴더의 README.md와 AGENTS.md를 먼저 읽어줘. 기준 화면을 참고해 이 단원에서 바뀌는 배치와 조작을 Tauri 창에 반영하고 공통 UI는 유지해줘. 자동 검사는 실제 API 호출 없이 fixture와 임시 DB·합성 파일을 사용해줘. Lab 01의 실제 Agents API 실행 경로를 유지해줘. 이번 단원의 목표 자동 이어가기는 검증 전용 fixture에만 연결해줘. 화면은 구현 전 참고하고 기준 코드와 비교 패치는 실습 후에만 열어줘.

실제 모드와 기본 fixture에서 목표 자동 이어가기를 끄고, 이 단원의 자동 후속은 검증 전용 fixture에서만 구현해줘.

검증 전용 fixture에서 유효한 첫 단계 결과와 후속 제안을 확인한 뒤 사용자가 명시적으로 허용하면 자동 후속 한 번만 같은 Goal·Session에 연결해줘. 제출 전 권한 철회, 새 근거가 없거나 제안이 반복되는 경우, 결과 불명 및 재시작 이후 재전송 차단을 검증해줘. 실제 모드에서는 목표 자동 이어가기를 끄고, 이 검증에서 실제 API는 호출하지 마. 자동 실행 확인에만 --fixture와 --goal-auto-fixture를 함께 쓰고, 기본 fixture와 분리해 검증해줘.

완료 기준은 다음과 같아. 검증 전용 fixture에서 사용자가 허용하고 진척 근거가 있으면 같은 Session에 후속 Turn을 한 번만 제출한다. 권한 철회·반복 제안·진척 없음·결과 불명 시 새 후속 제출을 차단하고, 재시작 뒤 재전송도 차단한다. 실제 모드와 기본 fixture에서는 목표 자동 이어가기가 꺼져 있다.

내가 다시 실행할 명령과 관찰 결과, 미확인 항목을 기록해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npm run test:types`, `npx playwright test --config playwright.g2.config.ts --project=ko --project=en`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. 전용 fixture와 별도 DB에서 같은 Session 자동 후속 한 번, 권한 철회, 재시작 후 재전송 차단을 확인해줘. 실제 모드에서는 목표 자동 이어가기를 꺼 둬.

이 단원 검증은 Tauri fixture까지 실행해줘. 실제 모델 입력 한도는 0회이며 실제 API와 실제 Tauri 결과는 해당 없음으로 남겨줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · 검증 전용 fixture에서 사용자가 허용하고 진척 근거가 있으면 같은 Session에 후속 Turn을 한 번만 제출한다. 권한 철회·반복 제안·진척 없음·결과 불명 시 새 후속 제출을 차단하고, 재시작 뒤 재전송도 차단한다. 실제 모드와 기본 fixture에서는 목표 자동 이어가기가 꺼져 있다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch04-agent-capstone/01-g2-validation/README.md)

## 이 폴더의 앱 실행

macOS·Linux 셸에서 Python 3.12 이상과 Node.js 22.12 이상, npm을 사용한다. 두 터미널을 이 폴더에서 연다. 기본 데모는 API 키 없이 실행하며 실제 모드에서는 목표 자동 이어가기가 꺼져 있다.

첫 터미널에서 임시 DB와 합성 예제 폴더로 백엔드를 띄운다.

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

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 확인한다.

기본 fixture에서는 사용자가 다음 단계 실행을 눌러 저장한 목표를 이어간다. 자동 후속을 체험하려면 기본 백엔드를 먼저 종료하고 첫 터미널에서 아래 명령으로 **새 임시 DB를 쓰는 자동 이어가기 전용 fixture**를 시작한다.

```sh
g2_dir=$(mktemp -d)
python3 backend/src/mini_codex_backend/server.py --fixture --goal-auto-fixture \
  --config tests/e2e/fixtures/mcp.toml --sqlite-home "$g2_dir/db"
```

새 빈 대화에서 목표를 만들고 첫 단계를 실행한다. 첫 단계가 끝나면 목표 카드에서 후속 제안을 확인하고 **자동 후속 1회 허용**을 누른다. 이어서 같은 Session에 자동 후속 Run 한 건이 생기는지 본다. 철회와 재시작 후 재전송 차단은 아래 자동 검사에서 별도로 확인한다. 이 옵션은 기본 데모와 운영에서 사용하지 않는다.

데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다.

### Tauri 완료 확인

목표 자동 이어가기와 권한 철회는 이 단원에서 Tauri fixture로 확인한다. 기본 모드에서 자동 후속 옵션과 실행이 없는지 확인한다.

## 자동 검사

```sh
npm ci
npm test
npm run build
npm run test:types
```

두 실습 서버를 종료한다. Python 가상 환경과 fixture 패키지를 준비한 뒤 아래 명령으로 해당 단원의 브라우저 검증을 실행한다. 검사에서는 별도의 임시 DB와 합성 데이터를 사용한다.

```sh
. .venv/bin/activate
npx playwright install chromium
npx playwright test --config playwright.g2.config.ts --project=ko --project=en
```
