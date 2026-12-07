# 챕터 2 · 코딩 Agent

챕터 1에서 완성한 채팅 앱에 프로젝트 폴더 연결, 스냅샷, hosted 실행과 검토, 로컬 패치 적용을 차례로 추가한다. 자동 검사는 키 없이 fixture로 진행하고, hosted 연결과 실행을 추가한 단계는 Tauri에서 실제 Agents API도 수동 확인한다.

| 단계 | 중간 시작용 폴더 | 이 단계의 기준 앱과 안내 |
|---|---|---|
| 코딩 1 | [챕터 1 완료 앱](../ch01-core/06-work-progress/README.md) | [로컬 폴더·파일 범위·스냅샷](01-workspace-snapshots/) |
| 코딩 2 | [코딩 1 완료 앱](01-workspace-snapshots/) | [스냅샷과 hosted 환경 연결](02-hosted-snapshots/) |
| 코딩 3 | [코딩 2 완료 앱](02-hosted-snapshots/) | [Approval·실행·수정·테스트](03-coding-execution/) |
| Prep | [코딩 3 완료 앱](03-coding-execution/) | [Approval UX](04-approval-ux/) |
| 코딩 4 | [Approval UX 완료 앱](04-approval-ux/) | [Steering·로컬 패치 및 챕터 완료 앱](05-steering-local-patch/) |

**이어서 진행** · 이전 챕터를 마친 개인 작업 폴더에서 이 챕터를 이어간다. 이 챕터부터 합류할 때만 표에서 직전 단계 완료 폴더를 골라 한 번 복사한다. 아래는 이 챕터 첫 단원부터 시작하는 예다.

```sh
practice_dir="$HOME/mini-codex-practice-06-work-progress"
mkdir "$practice_dir" &&
  cp -R ch01-core/06-work-progress "$practice_dir/app" &&
  cd "$practice_dir/app"
```

각 단원 프롬프트는 이 저장소의 안내에서 복사한다. 현재 개인 작업 폴더에서 시작 조건을 점검하고 구현한 뒤, 해당 단원의 실행 명령과 완료 기준을 확인한다. 중간 단원부터 시작할 때는 예시 명령의 복사 원본을 표에 표시된 폴더로 바꾼다.

## 폴더로 비교하기

실습을 마치면 개인 작업 폴더를 같은 단원의 기준 앱과 비교한다. 코딩 1에서 추가된 내용을 확인하려면 저장소 루트에서 다음 명령을 실행한다.

```sh
git diff --no-index ch01-core/06-work-progress/backend/src ch02-coding-agent/01-workspace-snapshots/backend/src
```

프런트엔드를 비교할 때는 `backend/src`를 `src`로 바꾼다. 차이가 있는 경우 `git diff --no-index`의 종료 상태는 1이다.

## 챕터 완료 앱

[코딩 4 완료 앱](05-steering-local-patch/README.md#이-폴더의-앱-실행)에서 합성 프로젝트의 스냅샷, 예제 테스트 결과, 실행 중 추가 지시, 확인 뒤 적용과 복구를 체험할 수 있다. 이 앱이 [챕터 3 · Agent 심화](../ch03-agent-extensions/)의 시작점이다.
