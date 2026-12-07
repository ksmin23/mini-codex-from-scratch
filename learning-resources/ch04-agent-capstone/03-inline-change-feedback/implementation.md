# 마무리 3 · 코드 변경에 줄 단위 피드백 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

기존 변경 미리보기와 로컬 적용 확인·복구 흐름을 그대로 사용한다.

## 이번 단계의 구현 변경

피드백은 기준 변경과 줄 위치에 연결한다. 새 결과에서는 위치를 다시 확인하고, 같은 제출의 중복 Run을 차단한다.

## 상태와 실행 경계

참가자는 확인한 diff 위치의 의견을 바탕으로 후속 요청을 제출한다. 이 요청은 기존 Run의 검토 설정을 이어받는다. 로컬 파일 적용에는 기존의 별도 확인이 필요하며, 적용 전 현재 파일 조건을 검사한다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/inline_feedback.py`
- `backend/src/mini_codex_backend/local_patches.py`
- `src/components/InlineFeedback.tsx`
