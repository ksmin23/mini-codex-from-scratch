# Prep · 탐색 UX·Steering·압축 설정

## 이 단원 실습

**이어서 진행** · 직전 단원을 마친 개인 작업 폴더에서 아래 프롬프트로 구현한다. 장이 바뀌어도 그 폴더를 계속 사용한다.

**이 단원부터 시작** · 개인 폴더에 직전 단계 코드가 없다면 [직전 단계 완료 폴더](../03-persistence/)를 새 개인 작업 폴더에 한 번 복사한다.

구현 전에 [기준 화면](../../learning-resources/ch01-core/04-navigation-steering-compaction/README.md#실행-화면)을 참고한다. 기준 앱의 코드는 실습 후 비교한다.

## 시작 조건과 준비

- **시작 조건** · SQLite에서 프로젝트·대화를 복구할 수 있고 진행 중인 Run에 추가 지시를 보내는 흐름은 없다.
- **실습 준비** · 빈 TOML을 기본 경로에 사용한다. 압축 확인용 테스트는 임시 TOML의 `[mini_codex.compaction]`에 `async = false`를 지정하고, 별도 Playwright 설정 `playwright.compaction.config.ts`에서 해당 TOML과 새 임시 DB로 테스트용 백엔드를 시작한다. 탐색·Steering·압축을 각각 검사한다.
- **확인할 파일** · `tests/e2e/fixtures/empty.toml`, `tests/e2e/ux.spec.ts`, `tests/e2e/steering.spec.ts`, `tests/e2e/compaction.spec.ts`

```text
이 단원의 변경을 현재 개인 작업 폴더에서 직접 구현해줘. 현재 실습 프롬프트를 기준으로 삼고, 로컬 README에 이전 단원 안내가 있으면 배경으로만 참고해줘. 다른 단계 폴더를 통째로 복사하거나 현재 코드를 기준 앱으로 덮어쓰지 말아줘.

시작 조건도 점검해줘. SQLite에서 프로젝트·대화를 복구할 수 있고 진행 중인 Run에 추가 지시를 보내는 흐름은 없다. 조건이 맞지 않으면 파일을 바꾸기 전에 누락된 기능과 확인 방법을 알려줘.

실행·검증 준비도 같은 폴더에 갖춰줘. 빈 TOML을 기본 경로에 사용한다. 압축 확인용 테스트는 임시 TOML의 `[mini_codex.compaction]`에 `async = false`를 지정하고, 별도 Playwright 설정 `playwright.compaction.config.ts`에서 해당 TOML과 새 임시 DB로 테스트용 백엔드를 시작한다. 탐색·Steering·압축을 각각 검사한다. 확인할 파일은 `tests/e2e/fixtures/empty.toml`, `tests/e2e/ux.spec.ts`, `tests/e2e/steering.spec.ts`, `tests/e2e/compaction.spec.ts`야. 현재 있는 파일은 재사용하고 이 단원에 필요한 설정·합성 입력·테스트와 관련 npm 스크립트를 직접 추가하거나 갱신해줘. 의존성을 바꾼 경우 npm manifest와 잠금 파일을 함께 맞춰줘.

현재 실습 폴더의 README.md와 AGENTS.md를 먼저 읽어줘. 기준 화면을 참고해 이 단원에서 바뀌는 배치와 조작을 Tauri 창에 반영하고 공통 UI는 유지해줘. 자동 검사는 실제 API 호출 없이 fixture와 임시 DB·합성 파일을 사용해줘. Lab 01의 실제 Agents API 실행 경로를 유지하고 이 단원의 실제 연결도 아래 범위대로 구현해줘. 화면은 구현 전 참고하고 기준 코드와 비교 패치는 실습 후에만 열어줘.

실행 중 추가 지시를 같은 실제 Session의 활성 Turn에 연결해 접수와 적용을 구분하고, 관리형 압축의 요청·확인·발생을 별도로 표시해줘.

Projects·Recents 탐색과 프로젝트 생성 대화상자를 정리해줘. Prep · 실행 옵션부터 사용한 모델 메뉴·추론 슬라이더·속도 버튼을 이어 쓰고, 입력 상자 안쪽 하단의 기존 배치를 이어 쓰면서 이 단계의 Steering 조작을 추가해줘. 진행 중인 Run에 후속 지시를 연결하고 접수·반영 여부를 구분해줘. 관리형 압축의 동기·비동기 방식 설정과 fixture에서 실제 발생을 확인할 수 없다는 표시를 추가해줘. 압축 테스트는 명시적인 설정으로 시작한 백엔드에서 선택한 방식과 발생 미확인 표시가 새로고침 뒤에도 같은 Run에 남는지 검사해줘.

프로젝트 탐색과 지시 전달을 구분해 확인하며, fixture에는 압축 발생 미확인이 표시된다.

내가 다시 실행할 명령과 관찰 결과, 미확인 항목을 기록해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`, `npx playwright test tests/e2e/ux.spec.ts tests/e2e/steering.spec.ts`, `npx playwright test --config playwright.compaction.config.ts tests/e2e/compaction.spec.ts`이야. Playwright를 처음 사용하면 Chromium을 먼저 준비하고, 이 단원의 fixture 설정과 합성 데이터만 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. Projects·Recents 탐색, Steering 접수·반영 표시와 압축 설정 상태를 확인해줘.

자동 검사와 Tauri fixture가 통과한 뒤 백엔드에서 환경 변수 OPENAI_API_KEY 또는 현재 앱 루트의 .env.local을 사용할 수 있고 관련 권한이 있으면, fixture 백엔드를 종료하고 `uv run --project backend --locked python backend/src/mini_codex_backend/server.py`로 실제 백엔드를 시작해줘. 설치나 설정이 필요하면 이 단원의 준비와 실행 안내를 적용해줘. /api/health에서 mode가 agents이고 설정 오류가 없는지 확인한 뒤 Tauri에서 조작해줘. DB를 쓰는 단계는 fixture와 다른 임시 DB를 사용하고 재시작 검증에서는 같은 DB를 다시 열어줘. 실제 검증 한도는 Tauri 입력·계속·Steering을 합쳐 최대 2회, 실제 모드 시작 후 최대 5분이야. 실제 도구와 원격 Turn은 단원에 지정한 경로만 허용하고 실행 수를 따로 기록해줘. 더 낮은 단원별 한도를 우선하고 결과 불명·한도 도달·접근 오류이면 추가 전송하거나 재시도하지 마. “서울의 계절별 산책 계획을 네 단락으로 써줘.”를 보내고 실행 중 “겨울 항목을 한 문장으로 줄여줘.”를 최대 한 번 추가해줘. 접수와 같은 Turn 반영을 따로 기록해줘. 압축 설정은 읽어 확인하고 압축 발생을 유도하는 장문이나 재시도는 생략해줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

**완료 기준** · 프로젝트 탐색과 지시 전달을 구분해 확인하며, fixture에는 압축 발생 미확인이 표시된다.

실습 후 개인 작업 폴더의 소스·테스트·설정을 이 폴더와 비교한다. [챕터 목차](../README.md)에 폴더 비교 명령과 다음 단계가 있다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch01-core/04-navigation-steering-compaction/README.md)

## 이 폴더의 앱 실행

Python 3.12 이상, Node.js 22.12 이상과 npm을 준비한다. 이 폴더에서 두 터미널을 열고 아래 순서로 실행한다. 교육용 백엔드는 Python 표준 라이브러리의 fixture 경로를 사용한다.

첫 번째 터미널에서 백엔드를 띄운다.

```sh
practice_dir=$(mktemp -d)
python3 backend/src/mini_codex_backend/server.py --fixture \
  --config tests/e2e/fixtures/empty.toml --sqlite-home "$practice_dir/db"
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

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 확인한다. Projects와 Recents에서 대화를 찾는다. 실행 중 추가 지시의 접수·반영 상태를 확인한다. 관리형 압축 방식 설정과 실제 압축 발생 여부는 별도로 본다.

다음 앱을 열기 전에 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 기본 포트는 백엔드 8765와 프런트엔드 1420이다.
같은 실습 데이터를 복원하려면 동일한 `practice_dir`로 백엔드만 다시 시작한다. 새 실습은 새 임시 디렉터리에서 진행한다.

### Tauri 실제 API 확인

복사용 프롬프트로 이 검증을 직접 실행한다. 실제 제출은 최대 2회, 실제 모드 시작 후 최대 5분이다. 대상 동작과 제출 수·관측된 원격 Turn 수를 구분해 기록한다.

실습 준비의 실제 모드 명령으로 백엔드를 시작하고 이번 단원에 필요한 설정만 사용한다. 실행 중 추가 지시의 접수와 반영 상태를 각각 확인한다. 압축은 설정 확인과 실제 발생 증거를 구분하고 발생을 유도하는 장문 호출은 기본 실습에 포함하지 않는다.

## 자동 검사

```sh
npm test
npm run build
```

수동 실행 중인 두 서버를 먼저 종료한다. 탐색과 Steering은 기본 Playwright 설정으로 확인한다.

```sh
npx playwright test tests/e2e/ux.spec.ts tests/e2e/steering.spec.ts
```

앞선 브라우저 검사가 끝나면 직접 작성한 설정으로 압축 검사를 실행한다. 동기 모드 요청과 압축 발생 미확인 표시가 재접속 후에도 남는지 확인한다.

```sh
npx playwright test --config playwright.compaction.config.ts tests/e2e/compaction.spec.ts
```

실습 후 비교할 기준 앱에서는 기본 설정으로 아래 검사를 실행한다. 기준 앱의 이 검사는 기본 백그라운드 모드 표시를 확인한다.

```sh
npx playwright test tests/e2e/compaction.spec.ts
```
