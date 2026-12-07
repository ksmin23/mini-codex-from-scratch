# Lab 02 · 대화·프로젝트 저장 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

기존 대화·Run ID, 요청 중복 방지, 스트리밍과 재접속 계약을 이어받는다.

## 이번 단계의 구현 변경

서비스는 프로젝트·대화 관계와 Run 이력을 SQLite에 저장한다. 화면은 대화 식별자를 기준으로 이력을 조회한다.

## 상태와 실행 경계

새로고침 검증과 프로세스 재시작 검증을 구분한다. 기존 DB 경로를 그대로 지정해야 저장 복구를 확인할 수 있다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/storage.py`
- `backend/src/mini_codex_backend/service.py`
- `src/main.tsx`
