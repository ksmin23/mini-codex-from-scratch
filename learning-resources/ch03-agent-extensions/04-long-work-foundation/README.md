# Prep · 장기 작업 저장과 복구 · 참고 자료

[단원 실행 안내](../../../ch03-agent-extensions/04-long-work-foundation/README.md)

## 요구사항

마감·취소·사용량 불명에서 다음 실행이 차단되는지 확인한다.

## 구현 상세

SQLite에 상태와 예산을 남기고 같은 DB로 재시작한 뒤 복구한다.

[요구사항 문서](requirements.md) · [구현 상세 문서](implementation.md)

## 검증 요약

키 없는 fixture에서 마감·취소 및 백엔드 실제 재시작 후 복원을 확인했다.

## 실행 화면

![마감 시간이 지난 장기 작업의 상태 카드](screenshots/screen.png)

마감 시간이 지난 장기 작업의 상태 카드. 브라우저 · 한국어 · fixture.
