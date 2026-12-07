# Prep · Approval UX · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

자동 검토가 고정된 hosted 코딩 작업과 Run별 스냅샷·테스트 기록을 이어받는다.

## 이번 단계의 구현 변경

이전 단계의 고정 자동 검토를 실행별 선택으로 확장한다. 입력창에서 자동 검토와 자동 검토 없음 중 하나를 고르면 서비스가 요청값을 새 코딩 Run에 저장한다. 실행 카드의 적용 상태는 요청값과 따로 표시한다.

## 상태와 실행 경계

백엔드에 확인된 상태가 없으면 적용 완료로 표시하지 않는다. 카드 세부 상태는 해당 Run에서 다시 연다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/approval.py`
- `src/components/Approval.tsx`
- `src/main.tsx`
