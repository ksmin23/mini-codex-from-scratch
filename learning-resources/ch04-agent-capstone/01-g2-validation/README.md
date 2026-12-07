# 마무리 1 · 목표 자동 이어가기 (검증 전용) · 참고 자료

[단원 실행 안내](../../../ch04-agent-capstone/01-g2-validation/README.md)

## 요구사항

검증 전용 fixture에서 유효한 권한과 진척 근거가 있을 때만 자동 후속 한 건을 실행한다.

## 구현 상세

저장한 예약을 공통 Run 생성·제출에 연결한다. 철회·결과 불명·재시작에서 재전송을 막는다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

Chromium·Tauri 검증 전용 fixture에서 확인했다. 운영 자동 재개는 비활성이다.

## 실행 화면

![허용한 자동 후속이 완료된 상태](screenshots/screen.png)

허용한 자동 후속이 완료된 상태. 브라우저 · 한국어 · 자동 이어가기 전용 fixture.
