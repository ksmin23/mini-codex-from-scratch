# Lab 03 · 문서 결과물 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

기존 대화·Run 조회와 Steering 흐름을 이어받는다.

## 이번 단계의 구현 변경

문서 처리 경로에서 파일 참조를 정리해 관련 Run에 결과물을 연결한다. 화면은 해당 참조로 미리보기와 저장을 진행한다.

## 상태와 실행 경계

과거 hosted 실행에서 회수한 실제 파일과 교육용 fixture가 돌려주는 파일은 각각의 검증 범위에서 비교한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/documents.py`
- `backend/src/mini_codex_backend/hosted.py`
- `src/main.tsx`
