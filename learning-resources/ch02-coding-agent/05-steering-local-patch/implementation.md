# 코딩 4 · Steering과 로컬 패치 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

일반 답변의 Steering 전달, hosted 코딩 결과 조회, 두 검토 모드의 Run 기록을 이어받는다.

## 이번 단계의 구현 변경

Steering은 현재 Run에 연결한다. 로컬 적용은 검토한 원본과 현재 파일의 상태를 다시 대조한다.

## 상태와 실행 경계

패치 코드는 사용자가 확인한 변경과 복구에 필요한 원본을 연결한다. 수정 실험에는 복사한 합성 폴더를 사용한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/local_patches.py`
- `backend/src/mini_codex_backend/steering.py`
- `src/main.tsx`
