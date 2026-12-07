# 심화 4 · 목표 저장과 직접 이어가기 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

공통 SQLite 상태·예산 보호와 기존 읽기 위임 선택 흐름을 이어받는다.

## 이번 단계의 구현 변경

목표와 개별 Run을 연결한다. 실행 출력에서 다음 단계 제안을 관측하고 사용자의 명시적 계속 입력을 기다린다.

## 상태와 실행 경계

목표 코드가 다음 단계 조건을 판단한다. 화면이나 백엔드를 다시 열어도 자동으로 다음 Run을 만들지 않는다. 참가자의 명시적 계속 요청으로만 다음 Run을 시작한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/goals.py`
- `backend/src/mini_codex_backend/goal_output.py`
- `src/components/Goals.tsx`
