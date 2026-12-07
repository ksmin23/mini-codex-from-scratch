# 마무리 3 · 코드 변경에 줄 단위 피드백

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../02-long-work-integration/README.md)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전에 [기준 화면](../../learning-resources/ch04-agent-capstone/03-inline-change-feedback/README.md#실행-화면)을 참고한다. 기준 앱의 코드는 실습 후 비교한다.

## 시작 조건과 준비

- **시작 조건** · 패치 검토·적용 확인과 장기 작업 통합 검증이 동작하고 diff 줄 의견으로 후속 Run을 만들 수는 없다.
- **실습 준비** · 이전 합성 프로젝트를 임시 복사한 뒤 오래된 줄 재확인·중복 요청·쓰기 취소 검사를 추가한다.
- **확인할 파일** · `examples/workspace/demo-api`, `tests/e2e/fixtures/mcp.toml`, `playwright.inline-feedback.config.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

시작 조건도 점검해줘. 패치 검토·적용 확인과 장기 작업 통합 검증이 동작하고 diff 줄 의견으로 후속 Run을 만들 수는 없다. 조건이 맞지 않으면 파일을 바꾸기 전에 누락된 기능과 확인 방법을 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. 이전 합성 프로젝트를 임시 복사한 뒤 오래된 줄 재확인·중복 요청·쓰기 취소 검사를 추가한다. 확인할 파일은 `examples/workspace/demo-api`, `tests/e2e/fixtures/mcp.toml`, `playwright.inline-feedback.config.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

현재 실습 폴더의 README.md와 AGENTS.md를 먼저 읽어줘. 기준 화면을 참고해 이 단원에서 바뀌는 배치와 조작을 Tauri 창에 반영하고 공통 UI는 유지해줘. 자동 검사는 실제 API 호출 없이 fixture와 임시 DB·합성 파일을 사용해줘. Lab 01의 실제 Agents API 실행 경로를 유지하고 이 단원의 실제 연결도 아래 범위대로 구현해줘. 화면은 구현 전 참고하고 기준 코드와 비교 패치는 실습 후에만 열어줘.

확인한 diff 의견을 실제 다음 Run에 연결해줘. 오래된 위치 재확인·재제출 차단·별도 로컬 쓰기 확인을 유지해줘.

diff의 이전·이후 줄에 의견을 저장하고, 새 diff에서 오래된 위치를 다시 확인한 뒤에만 후속 요청을 보낼 수 있게 해줘. 같은 요청 ID의 중복 제출을 막고 합성 폴더 적용 전 별도 확인을 유지해줘.

완료 기준은 다음과 같아. 위치를 다시 확인한 후에만 후속 Run 한 건이 생기고, 취소 시 파일은 그대로이며 적용 후 복원할 수 있다.

내가 다시 실행할 명령과 관찰 결과, 미확인 항목을 기록해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npm run test:types`, `npx playwright test --config playwright.inline-feedback.config.ts --project=ko-900 --project=en-900 --project=ko-1160 --project=en-1160`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. 합성 diff의 오래된 위치 재확인, 후속 요청 중복 방지, 로컬 적용 취소 시 쓰기 0회를 확인해줘.

자동 검사와 Tauri fixture가 통과한 뒤 백엔드에서 환경 변수 OPENAI_API_KEY 또는 현재 앱 루트의 .env.local을 사용할 수 있고 관련 권한이 있으면, fixture 백엔드를 종료하고 `uv run --project backend --locked python backend/src/mini_codex_backend/server.py`로 실제 백엔드를 시작해줘. 설치나 설정이 필요하면 이 단원의 준비와 실행 안내를 적용해줘. /api/health에서 mode가 agents이고 설정 오류가 없는지 확인한 뒤 Tauri에서 조작해줘. DB를 쓰는 단계는 fixture와 다른 임시 DB를 사용하고 재시작 검증에서는 같은 DB를 다시 열어줘. 실제 검증 한도는 Tauri 입력·계속·Steering을 합쳐 최대 2회, 실제 모드 시작 후 최대 5분이야. 실제 도구와 원격 Turn은 단원에 지정한 경로만 허용하고 실행 수를 따로 기록해줘. 더 낮은 단원별 한도를 우선하고 결과 불명·한도 도달·접근 오류이면 추가 전송하거나 재시도하지 마. 합성 예제로 기존 패치가 없다면 “기존 health 동작을 보존하며 readiness 함수를 추가해줘.”를 한 번 보내고 새 패치의 줄에 “readiness 함수에 짧은 문서 문자열을 추가해줘.”라는 의견으로 실제 후속 Run을 한 번 보내줘. 줄 위치와 Run 연결을 확인하고, 로컬 적용·취소·원본 복원은 임시 복사본에서 확인해줘. 최종 디버그 번들을 확인할 때는 기존 결과를 열어 새 입력 없이 대조해줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · 위치를 다시 확인한 후에만 후속 Run 한 건이 생기고, 취소 시 파일은 그대로이며 적용 후 복원할 수 있다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch04-agent-capstone/03-inline-change-feedback/README.md)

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

1. 프로젝트를 만들면서 예제 폴더를 연결한다. 브라우저에서는 **폴더 선택 · Fixture**를 누르고, 데스크톱에서는 **폴더 선택**으로 첫 터미널에서 복사한 `$fixture_dir/demo-api`를 지정한다. **파일 범위 검토 → 파일 목록 확인**에서 `app.py`만 선택해 스냅샷을 확정한다.
2. 프로젝트의 새 대화에서 **다음 실행에 저장 스냅샷 사용**과 **Hosted 작업본에서 테스트·코드 수정**을 켠다. `app.py의 변경안을 제안해줘.`를 보낸 뒤 **변경 검토·로컬 적용**에서 diff 줄에 의견을 저장한다. 예를 들어 `greeting(name)은 유지해줘.`라고 적는다.
3. 대화에서 두 옵션이 켜져 있는지 확인하고 같은 스냅샷으로 다시 변경안을 요청한다. 새 패치에서 **새 위치 확인**을 누르고 줄을 선택한 뒤 **이 위치로 확인 → 후속 수정 검토**에서 의견을 반영한 요청을 보낸다. 후속 Run이 한 건 생기는지 확인한다.
4. 후속 Run의 **변경 검토·로컬 적용 → 다시 검사**에서 적용할 대상을 확인한다. **로컬에 적용** 확인을 취소하면 파일이 그대로다. 다시 열어 적용을 확인한 뒤 **기준 파일로 복구**를 선택하고 확인한다.

실습 후 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 적용과 복구는 첫 터미널에서 복사한 예제 폴더에만 수행한다.

### Tauri 실제 API 확인

복사용 프롬프트로 이 검증을 직접 실행한다. 실제 제출은 최대 2회, 실제 모드 시작 후 최대 5분이다. 대상 동작과 제출 수·관측된 원격 Turn 수를 구분해 기록한다.

실습 준비의 실제 모드 명령으로 백엔드를 시작하고 이번 단원에 필요한 설정만 사용한다. Tauri에서 합성 diff 의견으로 실제 후속 Run 한 건을 확인한다. 챕터 4의 최종 산출물은 데스크톱 앱이므로 Appendix의 디버그 번들 절차로도 같은 흐름을 점검한다. 로컬 적용 취소와 바이트 복원은 임시 합성 폴더에서 검증한다.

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
npx playwright test --config playwright.inline-feedback.config.ts --project=ko-900 --project=en-900 --project=ko-1160 --project=en-1160
```
