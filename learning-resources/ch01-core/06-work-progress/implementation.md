# Lab 04 · 작업 과정과 CSV · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

문서 결과물 카드, 미리보기와 다운로드 경로를 이어받는다.

## 이번 단계의 구현 변경

작업 과정 모듈이 실행 중 관측한 상태와 출력 일부를 구성한다. CSV 모듈은 집계와 표 미리보기를 담당한다.

## 상태와 실행 경계

화면의 작업 과정과 최종 문서 카드는 같은 Run을 기준으로 연결한다. 중단 후 작업 기록을 재조회해도 결과물 계약은 유지한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/progress.py`
- `backend/src/mini_codex_backend/csv_data.py`
- `src/main.tsx`
