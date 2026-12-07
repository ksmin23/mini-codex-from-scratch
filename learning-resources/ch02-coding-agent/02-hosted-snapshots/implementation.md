# 코딩 2 · hosted 환경 연결 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

폴더 연결, 파일 범위 검토, 검토한 파일의 로컬 스냅샷 저장 흐름을 이어받는다.

## 이번 단계의 구현 변경

스냅샷 전달 모듈이 저장된 파일 묶음과 해당 Run의 환경 참조를 연결한다.

## 상태와 실행 경계

동일 스냅샷을 다시 사용하는 흐름과 폴더 변경 후 새로 연결하는 흐름을 별도로 관찰한다. 로컬 폴더를 실시간으로 동기화하는 단계는 아니다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/snapshot_hosted.py`
- `backend/src/mini_codex_backend/workspaces.py`
- `src/main.tsx`
