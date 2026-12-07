# 심화 1 · 읽기 전용 MCP 연결 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

기존 Run과 작업 과정 기록, 프로젝트 테스트의 수동 승인 경로를 이어받는다.

## 이번 단계의 구현 변경

연결 구성과 Run별 선택을 분리한다. 같은 Run의 이벤트에서 도구 호출을 찾고 결과와 출처를 연결한다.

## 상태와 실행 경계

연결 확인 실패와 실행 중 취소는 개별 단계로 처리한다. 교육용 실행은 로컬 MCP fixture를 사용한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/mcp.py`
- `backend/src/mini_codex_backend/agents.py`
- `src/main.tsx`
