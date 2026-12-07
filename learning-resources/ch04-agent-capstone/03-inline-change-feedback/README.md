# 마무리 3 · 코드 변경에 줄 단위 피드백 · 참고 자료

[단원 실행 안내](../../../ch04-agent-capstone/03-inline-change-feedback/README.md)

## 요구사항

diff 위치에 의견을 남기고 새 패치에서 오래된 위치를 다시 확인한다.

## 구현 상세

확인 위치와 승인 토큰을 실행에 연결하고 후속 Run 중복을 막는다. 로컬 쓰기 전에 별도 확인을 요구한다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

한영 900×700 Tauri fixture에서 재확인·중복 차단·적용 취소 시 쓰기 0회를 검증했다.

## 실행 화면

![위치 재확인과 후속 요청 뒤의 로컬 적용 확인](screenshots/screen.png)

위치 재확인과 후속 요청 뒤의 로컬 적용 확인. Tauri · 한국어 · fixture.
