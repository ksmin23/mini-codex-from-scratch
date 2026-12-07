# Prep · 장기 작업 저장과 복구 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

기존 SQLite 저장과 실행별 도구 선택·Skill 고정 해시를 이어받는다.

## 이번 단계의 구현 변경

공통 저장 구조에서 실행 상태와 예산을 연결하고 시작 시 복구 경계를 판단한다.

## 상태와 실행 경계

교육용 상태 카드는 fixture 전용이다. 실행 의도와 예약값을 저장하고, 전송 중이던 상태가 재시작 시 결과 불명으로 남으면 저장된 원격 참조 없이 다시 보내지 않는다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/foundation.py`
- `backend/src/mini_codex_backend/foundation_fixture.py`
- `backend/src/mini_codex_backend/budgets.py`
- `backend/src/mini_codex_backend/storage.py`
