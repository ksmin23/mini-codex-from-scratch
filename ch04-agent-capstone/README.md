# 챕터 4 · 마무리 실습

저장한 목표를 사용자가 직접 이어갈 수 있는 앱에서 출발한다. 목표 자동 이어가기 (검증 전용), 위임·목표 이어가기와 복구, 코드 변경에 줄 단위 피드백을 차례로 실습한다. 전체 과정의 최종 앱은 세 번째 폴더에서 실행할 수 있다.

| 단계 | 중간 시작용 폴더 | 이 단계의 기준 앱과 안내 |
|---|---|---|
| 마무리 1 | [챕터 3 목표 저장과 직접 이어가기 완료 앱](../ch03-agent-extensions/06-persistent-goals/README.md) | [목표 자동 이어가기 (검증 전용)](01-g2-validation/) |
| 마무리 2 | [목표 자동 이어가기 검증 완료 앱](01-g2-validation/) | [위임·목표 이어가기와 복구](02-long-work-integration/) |
| 마무리 3 | [통합 검증 완료 앱](02-long-work-integration/) | [코드 변경에 줄 단위 피드백 및 최종 앱](03-inline-change-feedback/) |

**이어서 진행** · 이전 챕터를 마친 개인 작업 폴더에서 이 챕터를 이어간다. 이 챕터부터 합류할 때만 표에서 직전 단계 완료 폴더를 골라 한 번 복사한다. 아래는 이 챕터 첫 단원부터 시작하는 예다.

```sh
practice_dir="$HOME/mini-codex-practice-06-persistent-goals"
mkdir "$practice_dir" &&
  cp -R ch03-agent-extensions/06-persistent-goals "$practice_dir/app" &&
  cd "$practice_dir/app"
```

각 단원 프롬프트는 이 저장소의 안내에서 복사한다. 현재 개인 작업 폴더에서 시작 조건을 점검하고 구현한 뒤, 해당 단원의 실행 명령과 완료 기준을 확인한다. 중간 단원부터 시작할 때는 예시 명령의 복사 원본을 표에 표시된 폴더로 바꾼다.

## 폴더로 비교하기

첫 단계에서 추가된 전송 경계를 보려면 저장소 루트에서 다음 명령을 실행한다. 차이가 있으면 종료 상태는 1이다.

```sh
git diff --no-index ch03-agent-extensions/06-persistent-goals/backend/src ch04-agent-capstone/01-g2-validation/backend/src
```

통합 검증 단계는 앱 런타임을 변경하지 않는다. 두 번째 단원은 직전 단계와 `tests/` 및 해당 Playwright 설정을 비교한다. 인라인 변경 피드백은 `src/`와 `backend/src/`에서 이전 단계와의 차이를 확인한다.

## 최종 앱 바로 실행하기

[최종 앱 실행 안내](03-inline-change-feedback/README.md#이-폴더의-앱-실행)에 따라 Tauri 앱을 실행한다. API 키 없이 합성 예제로 프로젝트·스냅샷·문서·목표·패치 검토를 체험할 수 있다. 로컬 패치 적용은 복사한 예제 폴더에만 수행한다.

운영 모드와 기본 fixture는 목표 자동 이어가기를 실행하지 않는다. 목표 자동 이어가기를 실습할 때만 [검증 전용 안내](01-g2-validation/README.md)의 명시적 fixture 옵션과 별도 임시 DB를 사용한다.
