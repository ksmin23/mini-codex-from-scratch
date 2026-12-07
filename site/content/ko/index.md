---
title: Codex로 Mini-Codex 만들기
subtitle: OpenAI Agents API로 범용 데스크톱 에이전트를 만드는 단계별 실습
---

완성 앱을 먼저 열어 본 뒤, 공통 시작점을 한 번 복사해 같은 개인 작업 폴더에 기능을 하나씩 더합니다. 각 단계에서 Codex에 붙여 넣을 프롬프트와 브라우저에서 확인할 동작을 제공합니다.

## 완성 앱 먼저 체험하기

[완성 앱 ZIP 다운로드](/downloads/mini-codex-complete-macos-arm64.zip)

Apple Silicon Mac과 Python 3.12가 필요합니다. ZIP을 새 폴더에 풀고 `mini-codex-complete/`에서 아래 명령을 실행합니다.

```sh
python3.12 run_demo.py
```

[로컬 앱](http://127.0.0.1:1420/)에서 예시 질문을 전송한 뒤, 새 대화에서 **예제 회의 메모**를 첨부하고 팀 이메일 초안을 요청합니다. 결과 패널에서 `team-email.md`를 미리 보고 다운로드해 보세요. 화면은 로컬 fixture로 동작하며 실행에 API 키, Node.js, npm이 필요 없습니다. 아래 실습에서는 이 화면을 참고해 실제 Agents API에 연결되는 Tauri 데스크톱 앱을 만듭니다. 기본 실행에서는 목표 자동 이어가기가 꺼져 있습니다. 종료하려면 터미널에서 `Ctrl+C`를 누릅니다.

[실습 준비](setup.md)에서 소스와 도구를 준비하고, 챕터를 순서대로 진행합니다.

## 실습 목차
