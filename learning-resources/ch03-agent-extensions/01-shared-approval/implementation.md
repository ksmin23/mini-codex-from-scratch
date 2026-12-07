# Prep · 공통 승인과 예산 보호 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

hosted 요청에 적용하는 검토 모드와 로컬 파일 적용 확인을 이어받는다.

## 이번 단계의 구현 변경

등록한 도구만 승인 경로를 사용한다. 백엔드는 승인 요청과 실행 상태를 관련 Run에 보관한다.

## 상태와 실행 경계

예산 판단과 검토 UI를 분리한다. 사용자가 승인하기 전에는 로컬 작업에 들어가지 않는다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/local_tools.py`
- `backend/src/mini_codex_backend/approval.py`
- `backend/src/mini_codex_backend/budgets.py`
- `src/components/Approval.tsx`
