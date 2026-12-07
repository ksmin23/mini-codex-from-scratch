# Codex로 Mini-Codex 만들기

OpenAI Agents API로 범용 데스크톱 에이전트를 만드는 단계별 실습

**완성 앱 체험** · [체험용 ZIP 만들기와 실행](#완성-앱-zip-제작과-실행) 또는 [챕터 4 소스에서 실행](ch04-agent-capstone/03-inline-change-feedback/README.md#이-폴더의-앱-실행)으로 API 키 없이 최종 앱을 열 수 있다.

실제 OpenAI Agents API에 연결되는 Mini-Codex Tauri 앱을 단계별로 완성하는 자기주도 실습이다. Lab 01부터 실제 API를 구현하고 자동 검사는 키 없이 fixture에서 실행한다. [챕터 1 · 공통 Lab](ch01-core/)은 고정 Markdown 응답에서 시작해 스트리밍, 대화 저장, 문서 결과물, 작업 과정과 CSV까지 이어진다.

**처음 시작** · [공통 시작 앱](ch01-core/00-starter/)을 개인 작업 폴더로 한 번 복사한다. 같은 폴더에서 네 챕터의 21개 단원을 순서대로 이어간다. Prep도 현재 폴더에 직접 구현한다.

**챕터 1 완성 앱 바로 실행** · [작업 과정까지 포함한 앱](ch01-core/06-work-progress/README.md#이-폴더의-앱-실행)을 연다. API 키 없이 브라우저에서 대화, 프로젝트, 문서 결과물, CSV 작업 과정을 체험할 수 있다.

**중간부터 시작** · 해당 단원의 안내에서 직전 단계 완료 폴더를 찾아 새 개인 작업 폴더로 한 번 복사한다. 이후에는 그 폴더에서 계속 진행한다. 각 단계의 완료 코드는 실습 후 비교하거나 완성 상태를 체험할 때 사용한다. [실습 준비](site/content/ko/setup.md)에서 두 시작 경로의 명령을 확인한다.

[챕터 2 · 코딩 Agent](ch02-coding-agent/)는 챕터 1 완료 앱에 폴더 연결, 스냅샷, 승인·테스트, Steering과 로컬 패치를 추가한다.

**챕터 2 완성 앱 바로 실행** · [코딩 4 완료 앱](ch02-coding-agent/05-steering-local-patch/README.md#이-폴더의-앱-실행)에서 API 키 없이 대표 코딩 흐름을 체험할 수 있다.

[챕터 3 · Agent 심화](ch03-agent-extensions/)는 챕터 2 완료 앱에 공통 승인, MCP, Skills, 위임과 지속 목표를 추가한다. [챕터 3 완료 앱](ch03-agent-extensions/06-persistent-goals/README.md#이-폴더의-앱-실행)은 API 키 없이 저장한 목표를 직접 이어가는 흐름을 체험할 수 있다.

[챕터 4 · 마무리 실습](ch04-agent-capstone/)은 목표 자동 이어가기 (검증 전용), 장기 작업 통합 검증, 인라인 변경 피드백으로 이어진다. 기본 실행에서는 목표 자동 이어가기가 꺼져 있다.


## Appendix · 데스크톱 앱 실행

각 단원의 **이 폴더의 앱 실행**에서 백엔드 명령과 **데스크톱 앱으로 실행**을 확인한다. 공통 설치 요건과 최종 앱의 디버그 번들 빌드 방법은 [데스크톱 앱 실행 안내](site/content/ko/desktop.md)에 정리했다.

## 웹 실습 가이드

[사이트 구성·로컬 검증 안내](site/README.md)에서 같은 한국어 가이드를 GitHub Pages용과 ChatGPT Sites용으로 빌드할 수 있다. 첫 화면에는 완성 앱 ZIP이 있고, 4개 챕터의 각 단계에는 복사용 Codex 프롬프트가 있다. 프롬프트로 fixture 자동 검사와 Tauri 검증을 직접 실행한다. 실제 API 확인 대상 17개 단원에서는 키와 권한이 준비된 경우 단원별 예제와 호출 한도 안에서 실제 검증까지 진행하고 결과를 개인 실습 폴더에 기록한다. 다른 언어는 별도 번역 원고를 추가해 같은 챕터 순서로 빌드한다.


각 단원은 같은 색상 변수를 담은 로컬 `src/theme.css`를 사용한다. 단원 간 CSS 차이와 브라우저·Tauri 결과는 [공통 테마 검증](learning-resources/theme-verification.md)에 있다.

[실습 참고 자료](learning-resources/README.md)에서 단원별 요구사항, 구현 상세, 검증 요약과 실행 화면을 확인한다. 공통 시작점을 한 번만 복사한 검증은 [21개 단원 연속 실습 기록](learning-resources/single-folder-rehearsal.md)에 정리했다.

## 완성 앱 ZIP 제작과 실행

### ZIP 만들기

`main` 브랜치의 저장소 루트에서 실행한다. 제작에는 Git, Python 3.12, Node.js 22.12 이상과 npm이 필요하다. 생성기는 현재 커밋의 챕터 4 최종 앱을 꺼내 잠금 파일로 웹을 빌드한다. 동봉할 Python wheel은 SHA-256을 확인한다.

```sh
python3.12 scripts/build_demo_zip.py
```

결과는 `dist/education/mini-codex-complete-macos-arm64.zip`에 생성된다. 다른 위치에는 `--output-dir`을 지정한다. PyPI에 접속할 수 없는 제작 환경에서는 원본 `pathspec==0.12.1` 및 macOS arm64 CPython 3.12용 `PyYAML==6.0.3` wheel을 같은 폴더에 두고 아래처럼 실행한다.

```sh
python3.12 scripts/build_demo_zip.py --wheel-dir /path/to/wheels
```

[생성 스크립트](scripts/build_demo_zip.py)는 `--ref`로 지정한 커밋의 최종 앱도 빌드할 수 있다. ZIP과 빌드 임시 파일은 Git 커밋에 포함하지 않는다.

### ZIP 실행하기

Apple Silicon Mac과 Python 3.12, 브라우저가 필요하다. 새 폴더에 ZIP을 풀고 `mini-codex-complete/`에서 동봉한 [실행 안내](scripts/demo/README.md)를 따른다.

```sh
python3.12 run_demo.py
```

[Mini-Codex 열기](http://127.0.0.1:1420/)에서 예제 채팅, 문서와 CSV, 인라인 피드백을 체험한다. 웹 빌드와 Python 패키지는 ZIP에 들어 있고, 실행할 때 Node.js, npm, API 키나 패키지 레지스트리 연결이 필요 없다. 종료는 `Ctrl+C`다. 실제 모드와 기본 fixture에서는 목표 자동 이어가기가 꺼져 있다.

### 재생성 검증

Apple Silicon macOS에서 같은 앱 소스와 wheel로 서로 다른 출력 폴더에 ZIP을 만들었고, 두 파일이 바이트 단위로 일치했다. ZIP 무결성을 확인했으며, 손상시킨 wheel은 SHA-256 검사에서 거절됐다. 검증 환경에서는 공개 PyPI 다운로드가 되지 않아 SHA-256을 확인한 원본 wheel을 `--wheel-dir`로 공급했다.

새 임시 폴더에 ZIP만 풀고 동봉 명령으로 실행했다. Node.js와 API 키 없는 실행 환경에서 한·영 Chromium 검사 10건이 통과했다. 스트리밍 중 재접속, 문서·CSV 미리보기와 다운로드, 인라인 피드백과 적용 취소·복구, 기본 실행에서 자동 이어가기 허용·철회 거절을 확인했다. 실제 Agents API·MCP 호출은 0회였다. `Ctrl+C` 종료 후 두 포트가 해제되고 임시 DB와 예제 작업 폴더가 삭제됐다.
