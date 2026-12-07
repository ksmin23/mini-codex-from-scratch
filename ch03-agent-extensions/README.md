# 챕터 3 · Agent 심화

챕터 2에서 완성한 코딩 Agent에 수동 승인, 공개 문서 도구, Skill, 장기 작업 저장, 읽기 전용 위임과 지속 목표를 차례로 추가한다. 자동 검사는 키 없이 fixture로 진행한다. 공통 승인·MCP·Skills·위임·지속 목표의 실제 API 연결을 구현하고, Tauri에서 각 단원의 수동 확인 항목을 검증한다. 장기 작업 저장과 복구 Prep은 합성 사례로 검증한다.

| 단계 | 중간 시작용 폴더 | 이 단계의 기준 앱과 안내 |
|---|---|---|
| Prep | [챕터 2 완료 앱](../ch02-coding-agent/05-steering-local-patch/README.md) | [공통 승인과 예산 보호](01-shared-approval/) |
| 심화 1 | [공통 승인 Prep](01-shared-approval/) | [읽기 전용 MCP 연결](02-readonly-mcp/) |
| 심화 2 | [읽기 전용 MCP 완료 앱](02-readonly-mcp/) | [Skills 등록과 사용](03-skills/) |
| Prep | [Skills 완료 앱](03-skills/) | [장기 작업 저장과 복구](04-long-work-foundation/) |
| 심화 3 | [장기 작업 저장과 복구 완료 앱](04-long-work-foundation/) | [읽기 중심 위임](05-readonly-delegation/) |
| 심화 4 | [읽기 중심 위임 완료 앱](05-readonly-delegation/) | [목표 저장과 직접 이어가기 및 챕터 완료 앱](06-persistent-goals/) |

**이어서 진행** · 이전 챕터를 마친 개인 작업 폴더에서 이 챕터를 이어간다. 이 챕터부터 합류할 때만 표에서 직전 단계 완료 폴더를 골라 한 번 복사한다. 아래는 이 챕터 첫 단원부터 시작하는 예다.

```sh
practice_dir="$HOME/mini-codex-practice-05-steering-local-patch"
mkdir "$practice_dir" &&
  cp -R ch02-coding-agent/05-steering-local-patch "$practice_dir/app" &&
  cd "$practice_dir/app"
```

각 단원 프롬프트는 이 저장소의 안내에서 복사한다. 현재 개인 작업 폴더에서 시작 조건을 점검하고 구현한 뒤, 해당 단원의 실행 명령과 완료 기준을 확인한다. 중간 단원부터 시작할 때는 예시 명령의 복사 원본을 표에 표시된 폴더로 바꾼다.

## 폴더로 비교하기

첫 Prep에서 달라진 백엔드를 보려면 저장소 루트에서 다음 명령을 실행한다.

```sh
git diff --no-index ch02-coding-agent/05-steering-local-patch/backend/src ch03-agent-extensions/01-shared-approval/backend/src
```

프런트엔드를 비교할 때는 각 경로의 `backend/src`를 `src`로 바꾼다. 차이가 있으면 명령은 종료 상태 1을 반환한다.

## 챕터 완료 앱

[목표 저장과 직접 이어가기 완료 앱](06-persistent-goals/README.md#이-폴더의-앱-실행)은 읽기 중심 위임과 사용자가 명시적으로 계속하는 목표를 포함한다. 목표 자동 이어가기는 비활성이다. 이 앱이 [챕터 4 · 마무리 실습](../ch04-agent-capstone/)의 시작점이다.
