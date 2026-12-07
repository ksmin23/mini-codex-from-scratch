# Prep · 탐색 UX·Steering·압축 설정 · 참고 자료

[단원 실행 안내](../../../ch01-core/04-navigation-steering-compaction/README.md)

## 요구사항

프로젝트 탐색과 실행 중 추가 지시를 지원하고 관리형 압축 설정을 적용한다.

## 구현 상세

추가 지시 접수와 결과 반영을 구분한다. 압축 설정을 해당 실행 경로와 연결한다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

Chromium에서 탐색·Steering·압축 설정을 확인했다. 최초 모달 시간 초과는 재실행에서 해소됐다. 압축 발생은 별도 실제 API 관측 항목이다.

## 실행 화면

![좁은 화면의 Projects·Recents와 새 프로젝트 메뉴](screenshots/screen.jpg)

좁은 화면의 Projects·Recents와 새 프로젝트 메뉴. 브라우저 · 한국어 · fixture.
