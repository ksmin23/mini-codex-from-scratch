# Lab 01 · 스트리밍 채팅 · 참고 자료

[단원 실행 안내](../../../ch01-core/01-streaming-chat/README.md)

## 요구사항

조각을 하나의 답변으로 이어 붙이고 중단·재접속 시 같은 실행을 복원한다.

## 구현 상세

Conversation과 Run을 분리하고 메모리 상태를 조회·구독한다. 동일 요청 ID는 기존 Run에 연결한다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

한영 Chromium에서 스트리밍·재접속·중단·실패 6건을 확인했다. 이번 기준 화면은 업데이트된 Tauri 창에서 스트리밍이 완료된 뒤 촬영했다.

## 실행 화면

![완료 답변 하단과 고정 입력창](screenshots/screen.png)

어두운 테마에서 스트리밍이 완료된 Run의 Markdown 답변과 고정 입력창. Tauri · 한국어 · fixture · 1160×760.
