# 심화 3 · 읽기 중심 위임 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

장기 작업의 상태·예산 처리와 읽기 전용 연결 선택을 이어받는다.

## 이번 단계의 구현 변경

위임 경로에서 부모 실행과 자식 Session의 관계를 보관하고 읽기 결과를 가져온다.

## 상태와 실행 경계

부모·자식 사용량을 구분해 회수하고 중단·마감 상태를 후속 실행에 적용한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/delegation.py`
- `backend/src/mini_codex_backend/service.py`
- `src/main.tsx`
