# 마무리 2 · 위임·목표 이어가기와 복구 · 참고 자료

[단원 실행 안내](../../../ch04-agent-capstone/02-long-work-integration/README.md)

## 요구사항

위임 인계와 직접 계속에서 제약·결정·파일 참조를 유지한다.

## 구현 상세

재시작 후 확실히 미전송인 Run만 한 번 재개하고 결과 불명 Run은 재전송하지 않는다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

같은 DB와 실제 백엔드 재시작으로 브라우저·Tauri fixture에서 복구 경계를 확인했다. Session 전환은 사용하지 않았다.

## 실행 화면

![위임 결과를 인계한 뒤 두 단계를 마친 목표](screenshots/screen.png)

위임 결과를 인계한 뒤 두 단계를 마친 목표. 브라우저 · 한국어 · fixture.
