# 21개 단원 공통 테마 검증

2026-12-07 KST · macOS arm64 · API 키 없는 로컬 fixture

## 폴더 간 비교

[공통 시작점의 테마](../ch01-core/00-starter/src/theme.css)를 21개 단원에 동일하게 두고 각 `src/style.css`에서 같은 폴더의 `theme.css`를 가져온다. 다른 단원이나 저장소 루트의 CSS를 읽지 않는다. 후반 단원에서 대체값으로 표시되던 스냅샷·Skills·장기 작업·위임 카드 등의 색상은 기존 값 그대로 테마 변수에 옮겼다.

[단원 순서](../site/curriculum.toml)를 기준으로 현재 폴더에서 인접한 20쌍의 파일을 직접 비교했다. 모든 `theme.css`가 바이트 단위로 일치했다. 공통 시작점과 Lab 01의 `style.css`도 같았고, 실행 옵션 Prep은 팝오버, Lab 02는 프로젝트·대화 목록 규칙을 추가했다. ‘목표 자동 이어가기 (검증 전용)’ 단원과 장기 작업 통합 검증 사이의 앱 코드는 같고, 통합 검증용 테스트와 설정이 추가된다. 변경 전후 CSS 선언을 변수의 실제 색상값으로 환원해 비교했으며, 후속 규칙으로 완전히 덮여 있던 기존 목표 카드의 중복 규칙 하나를 정리했다.

저장소 루트에서 대표 경계를 확인할 수 있다.

```sh
diff -u ch01-core/00-starter/src/theme.css ch04-agent-capstone/03-inline-change-feedback/src/theme.css
diff -u ch01-core/03-persistence/src/style.css ch01-core/04-navigation-steering-compaction/src/style.css
```

## 실행 검증

각 단원의 소스를 별도 임시 앱 폴더에 복사했다. 단계별로 잠금 파일에서 이미 설치한 npm 의존성을 사용했다. 저장 단원의 브라우저 fixture와 Tauri fixture에는 서로 다른 임시 SQLite DB를 사용했다.

| 챕터 | Chromium fixture | Tauri 빌드·fixture | npm 단위 검사 |
|---|---:|---:|---:|
| 공통 Lab | 7/7 | 7/7 | 32 |
| 코딩 Agent | 5/5 | 5/5 | 70 |
| Agent 심화 | 6/6 | 6/6 | 186 |
| 마무리 실습 | 3/3 | 3/3 | 117 |
| 합계 | 21/21 | 21/21 | 405 |

- Chromium에서 각 앱의 예시 질문을 보내 Markdown 제목과 표가 표시되는지 확인했다. 같은 응답 화면에 변경 전후 CSS를 적용해 1160×760과 640×760에서 계산된 스타일을 비교했다.
- Tauri는 `npm run tauri -- build --debug --bundles app -- --locked`로 빌드했다. 21개 앱에서 새 대화를 열어 예시 질문을 보내고 Markdown 결과가 표시되는지 확인했다. 처음 두 스트리밍 단원에서는 공유 WebView에 남은 대화 ID가 새 fixture에서 404를 반환했다. 새 대화 버튼으로 초기화한 뒤 다시 실행해 통과했다.
- 공통 시작점, 탐색 UX Prep, hosted 스냅샷, 목표 저장과 직접 이어가기, 인라인 변경 피드백의 1160×760 Tauri 창에서 배경·사이드바·입력 상자의 어두운 색을 확인했다.

최종 검토에서는 Chromium에서 실행 옵션 팝오버의 키보드 초점과 화면 내 배치 4건, 인라인 피드백의 위치 재확인·로컬 패치 적용 전 확인과 복구 2건도 다시 확인했다. 두 검사는 한국어와 영어에서 통과했다.

검증 범위는 공통 화면과 예시 채팅의 회귀 검사다. 실제 Agents API 호출은 0회이며, Windows 및 전체 단원별 실제 기능 재검증은 이번 범위에 포함하지 않았다.
