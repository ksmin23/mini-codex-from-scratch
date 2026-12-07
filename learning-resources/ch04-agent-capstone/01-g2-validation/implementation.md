# 마무리 1 · 목표 자동 이어가기 (검증 전용) · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

직전 단원의 목표·Run 저장, 같은 Session의 명시적 계속, 예산 차단을 이어받는다.

## 이번 단계의 구현 변경

예약을 지속 저장하고 공통 Run 생성·제출 흐름에 연결한다. 동의와 철회를 목표 카드에서 다룬다.

## 상태와 실행 경계

자동 후속 실습은 `--fixture`와 `--goal-auto-fixture`를 함께 켠 상태에서 진행한다. 기본 실행과 별도의 검증 경로다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/goal_reservation.py`
- `backend/src/mini_codex_backend/goals.py`
- `src/components/Goals.tsx`
