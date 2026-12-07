# 코딩 1 · 로컬 폴더와 스냅샷 · 참고 자료

[단원 실행 안내](../../../ch02-coding-agent/01-workspace-snapshots/README.md)

## 요구사항

프로젝트 폴더를 연결하고 포함할 파일을 검토한 뒤 스냅샷을 만든다.

## 구현 상세

선택한 파일만 고정하고 원본은 읽기만 한다. hosted 환경 전달은 다음 단계에서 다룬다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

Chromium에서 선택·제외와 응답 유실 후 저장 복구를 확인했다.

## 실행 화면

![포함 파일을 검토하고 확정한 스냅샷](screenshots/screen.png)

포함 파일을 검토하고 확정한 스냅샷. 브라우저 · 영어 · fixture.
