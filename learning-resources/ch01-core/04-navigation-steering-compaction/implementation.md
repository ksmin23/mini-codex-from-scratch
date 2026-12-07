# Prep · 탐색 UX·Steering·압축 설정 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

프로젝트·대화 관계와 Run 조회는 기존 SQLite 저장을 사용한다.

## 이번 단계의 구현 변경

화면은 프로젝트와 최근 대화를 나누고 실행 중 입력을 Steering 요청으로 연결한다. 백엔드는 추가 지시와 상태를 관련 실행에 연결한다.

## 상태와 실행 경계

TOML의 `mini_codex.compaction.async` 값을 실행 설정으로 사용한다. Run의 요청 방식과 fixture 시뮬레이션 표시를 따로 보여준다. fixture에서는 실제 압축 발생을 미확인으로 표시한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/steering.py`
- `backend/src/mini_codex_backend/config.py`
- `src/main.tsx`
