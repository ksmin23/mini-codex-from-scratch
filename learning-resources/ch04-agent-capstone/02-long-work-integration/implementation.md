# 마무리 2 · 위임·목표 이어가기와 복구 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

직전 단계의 앱 소스를 그대로 실행한다. 이 앱에는 위임·목표·복구 흐름이 구현돼 있다.

## 이번 단계의 구현 변경

이 단계에서 추가하는 코드는 통합 fixture 런처와 테스트다. 런처는 중단 시점을 제어하고, 검증은 앱의 기존 HTTP·SQLite 경로를 통해 같은 DB로 실제 백엔드를 다시 연다.

## 상태와 실행 경계

위임에서 검토한 결과만 목표에 옮기고 직접 계속 경로에서는 전달 상태별 복구를 확인한다. 세션 전환은 사용하지 않는다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `tests/support/long-work/serve_fixture.py`
- `backend/src/mini_codex_backend/foundation.py`
- `backend/src/mini_codex_backend/goals.py`
