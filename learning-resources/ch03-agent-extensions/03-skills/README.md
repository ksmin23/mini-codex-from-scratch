# 심화 2 · Skills 등록과 사용 · 참고 자료

[단원 실행 안내](../../../ch03-agent-extensions/03-skills/README.md)

## 요구사항

Skill과 필요한 MCP 도구를 선택하고 해당 Run의 Skill 정보를 다시 연다.

## 구현 상세

선택한 Skill을 해시로 식별해 실행에 고정하고 의존성을 검사한다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

Chromium에서 선택과 고정 해시를 확인했다. 실제 hosted 본문 읽기는 별도 원본 검증에 기록돼 있다.

## 실행 화면

![선택한 Skill로 실행한 문서 비교 결과](screenshots/screen.png)

선택한 Skill로 실행한 문서 비교 결과. 브라우저 · 한국어 · fixture.
