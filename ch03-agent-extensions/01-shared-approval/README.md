# Prep · 공통 승인과 예산 보호

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../../ch02-coding-agent/05-steering-local-patch/README.md)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전에 [기준 화면](../../learning-resources/ch03-agent-extensions/01-shared-approval/README.md#실행-화면)을 참고한다. 기준 앱의 코드는 실습 후 비교한다.

## 시작 조건과 준비

- **시작 조건** · hosted 검토와 로컬 패치 적용 확인은 동작하고 등록 작업의 수동 승인은 없다.
- **실습 준비** · 합성 unittest인 approval-demo.py를 준비한다. 예제 프로젝트의 임시 복사본에만 이 테스트를 넣고 승인·거절·취소·시간 초과를 검사한다. 합성 테스트에만 한정하고 실행 횟수를 기록한다.
- **확인할 파일** · `tests/e2e/fixtures/approval-demo.py`, `playwright.local-tools.config.ts`, `playwright.budget.config.ts`, `playwright.approval.config.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

시작 조건도 점검해줘. hosted 검토와 로컬 패치 적용 확인은 동작하고 등록 작업의 수동 승인은 없다. 조건이 맞지 않으면 파일을 바꾸기 전에 누락된 기능과 확인 방법을 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. 합성 unittest인 approval-demo.py를 준비한다. 예제 프로젝트의 임시 복사본에만 이 테스트를 넣고 승인·거절·취소·시간 초과를 검사한다. 합성 테스트에만 한정하고 실행 횟수를 기록한다. 확인할 파일은 `tests/e2e/fixtures/approval-demo.py`, `playwright.local-tools.config.ts`, `playwright.budget.config.ts`, `playwright.approval.config.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

현재 실습 폴더의 README.md와 AGENTS.md를 먼저 읽어줘. 기준 화면을 참고해 이 단원에서 바뀌는 배치와 조작을 Tauri 창에 반영하고 공통 UI는 유지해줘. 자동 검사는 실제 API 호출 없이 fixture와 임시 DB·합성 파일을 사용해줘. Lab 01의 실제 Agents API 실행 경로를 유지하고 이 단원의 실제 연결도 아래 범위대로 구현해줘. 화면은 구현 전 참고하고 기준 코드와 비교 패치는 실습 후에만 열어줘.

실제 API가 반환하는 승인 대기 상태를 등록된 합성 로컬 테스트와 연결해줘. 사용자 승인 전 실행 0회, 명시적 승인 뒤 1회, 대기 중 예산 제한과 상태 복구를 유지해줘.

신뢰된 합성 프로젝트의 등록된 `run_project_tests`에 수동 승인·거절을 추가해줘. 입력창의 승인 및 검토 버튼 하나에서 hosted 검토와 앱 작업을 별도 영역으로 표시해줘. Hosted 검토는 기존 두 모드를 유지해줘. 로컬 테스트를 켜면 항상 수동 승인을 요청하고, 끄면 도구를 제공하지 마. 두 실행 대상은 동시에 켤 수 없게 하고 팝오버 조작만으로 입력 제출, 승인 또는 테스트 실행이 일어나지 않게 해줘. 승인 대기 시간 한도와 취소·복구를 구현해줘.

승인한 요청만 한 번 실행된다. 거절·대기 만료·취소 시 로컬 실행은 0건이고 재접속 후에도 중복 실행이 없다.

내가 다시 실행할 명령과 관찰 결과, 미확인 항목을 기록해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npm run test:types`, `npx playwright test --config playwright.local-tools.config.ts --project=ko-1160 --project=en-1160`, `npx playwright test --config playwright.budget.config.ts --project=ko-1160 --project=en-1160`, `npx playwright test --config playwright.approval.config.ts --project=ko-1160 --project=en-1160`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. 등록된 합성 테스트가 승인 전 0회, 명시적 승인 후 1회 실행되는지 확인하고 거절·만료도 확인해줘.

자동 검사와 Tauri fixture가 통과한 뒤 백엔드에서 환경 변수 OPENAI_API_KEY 또는 현재 앱 루트의 .env.local을 사용할 수 있고 관련 권한이 있으면, fixture 백엔드를 종료하고 `uv run --project backend --locked python backend/src/mini_codex_backend/server.py`로 실제 백엔드를 시작해줘. 설치나 설정이 필요하면 이 단원의 준비와 실행 안내를 적용해줘. /api/health에서 mode가 agents이고 설정 오류가 없는지 확인한 뒤 Tauri에서 조작해줘. DB를 쓰는 단계는 fixture와 다른 임시 DB를 사용하고 재시작 검증에서는 같은 DB를 다시 열어줘. 실제 검증 한도는 Tauri 입력·계속·Steering을 합쳐 최대 1회, 실제 모드 시작 후 최대 5분이야. 실제 도구와 원격 Turn은 단원에 지정한 경로만 허용하고 실행 수를 따로 기록해줘. 더 낮은 단원별 한도를 우선하고 결과 불명·한도 도달·접근 오류이면 추가 전송하거나 재시도하지 마. 동봉 합성 프로젝트에서 등록된 run_project_tests만 한 번 요청해 승인 전 실행 0회를 확인해줘. 이 프롬프트에서 허용하는 동봉 합성 프로젝트의 등록 테스트 한 건에만 Tauri 승인 버튼을 눌러 실행 1회를 확인해줘. 요청 내용이 예상과 다르면 승인하지 말고 이유를 남겨줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · 승인한 요청만 한 번 실행된다. 거절·대기 만료·취소 시 로컬 실행은 0건이고 재접속 후에도 중복 실행이 없다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch03-agent-extensions/01-shared-approval/README.md)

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
cp tests/e2e/fixtures/approval-demo.py "$fixture_dir/demo-api/tests/test_approval_demo.py"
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

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 확인한다. 프로젝트를 만들고 예제 폴더를 연결한다. 브라우저에서는 **폴더 선택 · Fixture**를 누르고, 데스크톱에서는 **폴더 선택**으로 첫 터미널에서 복사한 `$fixture_dir/demo-api`를 지정한다. **파일 범위 검토 → 파일 목록 확인**에서 `tests/test_approval_demo.py`를 선택하고 스냅샷을 저장한다.

프로젝트의 새 대화에서 **다음 실행에 저장 스냅샷 사용**을 켠다. **승인 및 검토 설정**에서 **신뢰된 예제의 로컬 테스트 사용**을 켜고 `로컬 프로젝트 테스트를 요청하고 승인 대기해줘.`를 보낸다. **이번 실행 승인**으로 합성 unittest가 한 번 실행되는지 확인한다. 새 요청으로 **거절**, 승인 대기 중 **취소**, 아무 결정 없이 **대기 시간 만료**를 각각 확인한다. 세 경우 모두 로컬 테스트 실행 횟수는 0회다. 승인한 대화는 새로고침한 뒤 같은 요청이 다시 실행되지 않는지 확인한다.

단계를 바꾸기 전에 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 복구를 실습할 때는 같은 임시 DB로 다시 시작한다.

### Tauri 실제 API 확인

복사용 프롬프트로 이 검증을 직접 실행한다. 실제 제출은 최대 1회, 실제 모드 시작 후 최대 5분이다. 대상 동작과 제출 수·관측된 원격 Turn 수를 구분해 기록한다.

실습 준비의 실제 모드 명령으로 백엔드를 시작하고 이번 단원에 필요한 설정만 사용한다. 실제 승인 요청이 표시될 때 실행 0회를 확인한다. 신뢰한 합성 테스트만 승인해 1회를 확인하고 거절·취소·만료는 fixture에서 반복 검증한다.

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
npx playwright test --config playwright.local-tools.config.ts --project=ko-1160 --project=en-1160
npx playwright test --config playwright.budget.config.ts --project=ko-1160 --project=en-1160
npx playwright test --config playwright.approval.config.ts --project=ko-1160 --project=en-1160
```
