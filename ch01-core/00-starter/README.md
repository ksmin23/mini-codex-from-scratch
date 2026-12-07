# 공통 시작점

**처음 시작** · 이 공통 시작점 폴더를 개인 작업 폴더에 한 번 복사한다. 아래에서 시작 동작을 확인한 뒤 같은 폴더로 [Lab 01](../01-streaming-chat/)과 나머지 단원을 이어간다.

[요구사항·구현 상세·검증 기록과 실행 화면](../../learning-resources/ch01-core/00-starter/README.md)

[기준 화면](../../learning-resources/ch01-core/00-starter/README.md#실행-화면)을 참고해 Tauri 창에서 기본 화면을 확인한다. 공통 시작점부터 어두운 배경·사이드바·입력 상자와 파란 보내기 버튼을 사용한다. 실제 API는 다음 Lab 01에서 연결한다.

## 시작 조건과 준비

- **시작 조건** · 제공된 공통 시작점 앱에서 예제 질문의 고정 Markdown 응답과 한·영 전환을 확인할 수 있다.
- **실습 준비** · Python 3.12 이상, Node.js 22.12 이상, npm을 준비한다. 동봉된 Markdown 예제와 회의 메모는 이후 단원에서도 사용한다.
- **확인할 파일** · `examples/markdown/answer.md`, `examples/meeting-notes/meeting-notes.txt`

```text
현재 작업 폴더가 Mini-Codex 공통 시작 앱인지 확인하고 README.md와 AGENTS.md를 읽어줘. 예제 소스는 유지해줘. 바로 아래 실행 명령과 같은 fixture를 사용해줘.

검증도 직접 실행해줘. 자동 검사 명령은 `npm test`, `npm run build`이야. 이 단원의 fixture 설정과 합성 데이터를 사용해줘. 키 없는 자동 검사가 끝나면 해당 단원의 fixture 백엔드를 실행하고 `npm run tauri -- dev`로 실제 Tauri 창을 띄워 기준 화면과 비교해줘. 어두운 배경·사이드바·입력 상자와 파란 보내기 버튼이 기준 화면과 일치하는지 확인해줘. 예시 질문을 보내 고정 Markdown 제목·표·코드를 확인하고, 대화만 스크롤되는지와 앱을 다시 열었을 때 언어가 유지되는지 확인해줘.

이 단원 검증은 Tauri fixture까지 실행해줘. 실제 모델 입력 한도는 0회이며 실제 API와 실제 Tauri 결과는 해당 없음으로 남겨줘.

명령, 관찰한 증거와 결과(통과·실패·미실행·해당 없음)를 fixture 자동 검사, Tauri fixture, 실제 API, 실제 Tauri별로 실습 폴더의 README에 남겨줘. 창을 열거나 조작할 수 없으면 Tauri는 미실행 사유를 적고 HTTP 결과는 따로 기록해줘. 문제가 생기면 확인된 범위에서 보완하고 검증을 반복하되 실제 호출 한도는 유지해줘. 키를 프롬프트·출력·기록에 넣지 말아줘.
```

## 이 폴더의 앱 실행

Python 3.12 이상, Node.js 22.12 이상과 npm을 준비한다. 이 폴더에서 두 터미널을 열고 아래 순서로 실행한다. 교육용 백엔드는 Python 표준 라이브러리의 fixture 경로를 사용한다.

첫 번째 터미널에서 백엔드를 띄운다.

```sh
python3 backend/src/mini_codex_backend/server.py --fixture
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

[브라우저 앱](http://127.0.0.1:1420/) 또는 열린 **Mini-Codex** 창에서 어두운 테마와 파란 보내기 버튼을 확인한다. 예시 질문을 보내 Markdown 제목·표·코드를 확인한다. 대화 영역만 스크롤되는지 보고, 언어를 바꾼 뒤 브라우저를 새로고침하거나 데스크톱 앱을 다시 열어 설정이 유지되는지 확인한다.

다음 앱을 열기 전에 데스크톱 창을 열었다면 닫고, 두 터미널의 실습 프로세스를 `Ctrl+C`로 종료한다. 기본 포트는 백엔드 `8765`와 프런트엔드 `1420`이다.

## 자동 검사

```sh
npm test
npm run build
```
