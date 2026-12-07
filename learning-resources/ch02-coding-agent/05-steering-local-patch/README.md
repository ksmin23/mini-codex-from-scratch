# 코딩 4 · Steering과 로컬 패치 · 참고 자료

[단원 실행 안내](../../../ch02-coding-agent/05-steering-local-patch/README.md)

## 요구사항

추가 지시를 보내고 결과 패치를 검토한 뒤 로컬 적용 여부를 결정한다.

## 구현 상세

지시 접수와 반영을 구분하고 로컬 쓰기 전에 별도 확인을 요구한다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

합성 예제에서 적용 취소, 적용, 복원 뒤 원본 일치를 Chromium fixture로 확인했다.

## 실행 화면

![로컬 파일을 변경하기 전의 확인 화면](screenshots/screen.jpg)

로컬 파일을 변경하기 전의 확인 화면. Tauri · 한국어 · 실제 hosted 결과의 로컬 적용 검토. 이 이미지는 교육용 실행과 구분되는 과거 원격 검증 화면이다.
