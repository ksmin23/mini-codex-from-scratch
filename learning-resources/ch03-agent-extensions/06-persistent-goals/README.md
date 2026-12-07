# 심화 4 · 목표 저장과 직접 이어가기 · 참고 자료

[단원 실행 안내](../../../ch03-agent-extensions/06-persistent-goals/README.md)

## 요구사항

목표와 완료 기준을 저장하고 사용자가 직접 두 번째 단계를 시작한다.

## 구현 상세

Goal과 Run을 연결한다. 결과·사용량 불명 또는 예산 초과 시 후속 제출을 막는다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

Chromium에서 복원 뒤 Run 한 건이 유지되고, 명시적 계속 후 같은 Session에 두 번째 Run이 생겼다.

## 실행 화면

![첫 단계 뒤 명시적 계속을 기다리는 목표](screenshots/screen.png)

첫 단계 뒤 명시적 계속을 기다리는 목표. 브라우저 · 한국어 · fixture.
