# 코딩 3 · 승인, 실행, 수정, 테스트 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

스냅샷 선택과 Run별 hosted 환경 참조를 이어받는다.

## 이번 단계의 구현 변경

코딩 실행 경로는 스냅샷이 연결된 요청에서 코드 결과와 테스트 출력을 회수한다.

## 상태와 실행 경계

서비스는 코딩 Run의 검토 요청값을 `auto_review`로 저장한다. 화면은 검토 상태와 실행 로그를 함께 표시한다. 코딩 작업은 hosted 작업 복사본을 사용하며, 참가자의 로컬 원본은 그대로다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/coding.py`
- `backend/src/mini_codex_backend/snapshot_hosted.py`
- `src/main.tsx`
