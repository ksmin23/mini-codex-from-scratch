# 챕터 1 · 공통 Lab

고정 응답을 표시하는 앱에서 시작해 채팅을 스트리밍하고, 재시작 뒤 대화를 복원하고, 문서와 작업 과정까지 보여주는 앱을 만든다. 공통 시작점의 어두운 사이드바·대화 영역·입력 상자를 이어 쓰며, 각 단원에서 새 기능에 필요한 조작을 추가한다.

| 단계 | 중간 시작용 폴더 | 이 단계의 기준 앱과 안내 |
|---|---|---|
| 공통 시작점 | [고정 응답 앱](00-starter/) | [Markdown, 한·영, 고정 레이아웃 확인](00-starter/) |
| Lab 01 | [공통 시작점](00-starter/) | [스트리밍, 중단, 재접속](01-streaming-chat/) |
| Prep | [Lab 01](01-streaming-chat/) | [모델·추론·속도](02-execution-options/) |
| Lab 02 | [실행 옵션 Prep](02-execution-options/) | [대화·프로젝트 저장](03-persistence/) |
| Prep | [Lab 02](03-persistence/) | [탐색 UX·Steering·압축 설정](04-navigation-steering-compaction/) |
| Lab 03 | [탐색·Steering Prep](04-navigation-steering-compaction/) | [문서 결과물](05-document-artifacts/) |
| Lab 04 | [Lab 03](05-document-artifacts/) | [작업 과정·CSV 및 챕터 완료 앱](06-work-progress/) |

**처음부터 진행** · 공통 시작점을 한 번 복사한다. 이후 Lab과 Prep은 같은 개인 작업 폴더에 직접 구현한다. 처음 시작하거나 중간부터 합류해 개인 작업 폴더를 새로 만들 때 아래 명령을 저장소 루트에서 실행한다.

```sh
practice_dir="$HOME/mini-codex-practice"
mkdir "$practice_dir" &&
  cp -R ch01-core/00-starter "$practice_dir/app" &&
  cd "$practice_dir/app"
```

각 단원 프롬프트는 이 저장소의 안내에서 복사한다. 현재 개인 작업 폴더에서 시작 조건을 점검하고 구현한 뒤, 해당 단원의 실행 명령과 완료 기준을 확인한다. 중간 합류라면 예시 명령의 복사 원본을 표의 직전 단계 완료 폴더로 바꾸고, 이미 쓰는 경로가 있으면 새 작업 경로를 지정한다.

## 폴더로 비교하기

저장소 루트에서 다음 명령을 실행하면 공통 시작점과 Lab 01 사이에 바뀐 프런트엔드 파일을 볼 수 있다.

```sh
git diff --no-index ch01-core/00-starter/src ch01-core/01-streaming-chat/src
```

백엔드는 끝의 `src`를 `backend/src`로 바꾼다. 자기 구현을 비교할 때는 첫 번째 경로에 개인 작업 폴더의 같은 경로를 넣는다. `git diff --no-index`는 차이가 있으면 종료 상태 1을 반환한다.

## 챕터 완료 앱과 다음 단계

[챕터 1 완료 앱](06-work-progress/README.md#이-폴더의-앱-실행)에서 바로 실행할 수 있다. 이 폴더가 [챕터 2 · 코딩 Agent](../ch02-coding-agent/)의 시작점이다. 소스·테스트·설정·예제가 함께 있어 다른 단계 폴더를 복사할 필요가 없다. 브라우저 fixture는 Python 표준 라이브러리로 실행하고 npm 잠금 파일로 프런트엔드를 설치한다.
