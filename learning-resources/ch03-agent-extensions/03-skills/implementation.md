# 심화 2 · Skills 등록과 사용 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

기존의 Run별 읽기 전용 연결 선택과 검색 출처 표시를 이어받는다.

## 이번 단계의 구현 변경

Skill 메타데이터와 의존성을 확인한다. 실행에 선택된 Skill을 해시로 고정하고 결과와 연결한다.

## 상태와 실행 경계

fixture 읽기 관측과 실제 hosted 본문 읽기 검증을 구분한다. 과거 실제 증거는 검증 기록을 참고한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/skills.py`
- `backend/src/mini_codex_backend/mcp.py`
- `src/main.tsx`
