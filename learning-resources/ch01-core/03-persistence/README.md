# Lab 02 · 대화·프로젝트 저장 · 참고 자료

[단원 실행 안내](../../../ch01-core/03-persistence/README.md)

## 요구사항

같은 DB로 재시작해도 프로젝트·대화·Run 이력을 다시 연다.

## 구현 상세

프로젝트와 대화의 관계 및 Run 상태를 SQLite에 저장하고 선택한 대화의 이력만 읽는다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

별도 Chromium fixture에서 실제 백엔드를 재시작해 저장과 복원 2건을 확인했다.

## 실행 화면

![복구된 프로젝트 대화와 입력 상자 안쪽의 실행 옵션](screenshots/screen.png)

같은 DB로 백엔드와 앱을 다시 연 뒤 복구된 프로젝트 대화다. Run 상세는 제출 당시 요청값을, 열린 팝오버는 다음 실행의 기본값을 보여 준다. Tauri · 한국어 · fixture · 1160×760.
