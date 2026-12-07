# Lab 01 · 스트리밍 채팅 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

공통 시작점의 Markdown 렌더러, 언어 설정, 채팅 레이아웃을 그대로 사용한다.

## 이번 단계의 구현 변경

서버는 대화 생성·조회, 대화별 Run 등록, 이벤트 구독, Run 조회·취소를 분리한다. 서비스는 대화와 실행을 메모리에 보관한다.

## 상태와 실행 경계

화면은 조회한 상태와 이벤트를 같은 실행에 연결한다. TOML의 모델·시간 제한을 검증한 뒤 실행한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/server.py`
- `backend/src/mini_codex_backend/service.py`
- `backend/src/mini_codex_backend/config.py`
- `src/main.tsx`
