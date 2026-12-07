# 데스크톱 앱 실행

Tauri 데스크톱 앱이 실습의 최종 산출물입니다. 같은 Python 백엔드를 fixture 또는 실제 Agents API 모드로 별도 실행합니다. 브라우저는 빠른 확인과 자동 회귀 검사에 사용합니다. 첫 화면의 [완성 앱 ZIP](index.md)은 브라우저 체험용입니다. 데스크톱에서 최종 앱을 열려면 챕터 4 마지막 단계의 소스 폴더 `ch04-agent-capstone/03-inline-change-feedback`에서 실행합니다.

## 공통 준비

[실습 준비](setup.md)의 Git, Python, Node.js, npm에 Rust와 운영체제별 Tauri 빌드 도구를 추가합니다. macOS에서는 Xcode Command Line Tools를 설치하고 `rustc --version`, `cargo --version`, `xcode-select -p`로 확인합니다. Windows는 MSVC C++ Build Tools와 WebView2, Linux는 배포판별 WebKitGTK 등 시스템 패키지가 필요합니다. 단원별 셸 명령은 macOS·Linux 기준이며, 운영체제별 설치는 [Tauri 공식 준비 안내](https://v2.tauri.app/start/prerequisites/)를 참고합니다.

## 단원에서 데스크톱으로 확인

현재 단원의 **이 폴더의 앱 실행**에서 백엔드 명령과 **데스크톱 앱으로 실행**을 따르고, **실행 후 확인**에서 기준 화면과 동작을 비교합니다. 실제 API 검증은 해당 단원에 명시된 설정과 호출 한도를 적용합니다.

## 최종 데스크톱 앱 빌드와 확인

최종 개인 앱 폴더에서 `npm ci`로 설치하고, 브라우저와 Tauri 개발 서버를 닫은 다음 디버그 번들을 빌드합니다.

```sh
npm run tauri -- build --debug -- --locked
```

첫 터미널에서는 확인하려는 모드의 백엔드를 실행합니다. 만들어진 데스크톱 앱을 열어 합성 파일만 연결하고, 채팅·스냅샷·승인·결과물·재접속을 확인합니다. 실제 모드와 fixture의 결과를 별도로 기록하고, 실제 모드에서는 목표 자동 이어가기를 꺼 둡니다.
