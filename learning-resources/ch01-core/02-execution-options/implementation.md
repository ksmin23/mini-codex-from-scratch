# Prep · 실행 옵션 · 구현 상세

[단원 참고 자료](README.md)

## 이어받는 구현

대화별 실행·이벤트 구독과 TOML의 기본 모델 설정을 이어받는다.

## 이번 단계의 구현 변경

옵션 코드가 지원 조합과 기본값을 정한다. 서비스가 전송 시점의 값을 현재 Run에 고정한다.

## 상태와 실행 경계

선택기는 `src/components/ExecutionOptions.tsx`에 두고, 백엔드가 알려 준 허용 목록으로 메뉴와 슬라이더, 속도 버튼을 구성한다. 입력 상자 외곽은 `.composer`가 그리며, 내부에 테두리 없는 텍스트 영역과 옵션·보내기 버튼 줄을 둔다. 요약 버튼의 다음 실행 선택값과 이미 제출한 Run의 옵션을 구분한다. fixture에서 실제 우선 처리나 과금은 확인할 수 없다.

## 관련 코드

이 단원의 앱 폴더 기준 경로다.

- `backend/src/mini_codex_backend/options.py`
- `backend/src/mini_codex_backend/service.py`
- `src/main.tsx`
