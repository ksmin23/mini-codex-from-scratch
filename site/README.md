# Mini-Codex 실습 사이트

`main` 브랜치의 4개 챕터와 21개 단계를 하나의 MyST 가이드로 빌드합니다. 한국어 단원은 각 단계의 README에서 시작 조건과 실습 준비, Codex 프롬프트, 실행 명령, 완료 기준을 가져옵니다. 공통 시작점을 한 번 복사해 같은 작업 폴더에서 이어갑니다. 중간 단원에서 합류할 때는 직전 단계 완료 폴더에서 시작합니다. 장 소개는 마지막 단원의 실행 절로 연결합니다. 각 단원의 백엔드·Tauri 실행 명령은 단원별 README에서 가져오고, 공통 준비와 최종 앱 빌드 안내는 Appendix에 둡니다. 단원의 기준 화면은 해당 실행 자료의 스크린샷을 프롬프트 앞에 표시합니다. 실습 준비 페이지와 공통 웹 안내는 `content/ko/`에 있습니다.

단원 페이지의 **요구사항·구현 상세·검증 기록과 실행 화면** 링크는 저장소의 [실습 참고 자료](../learning-resources/README.md)를 같은 사이트의 페이지로 연결합니다. 각 단원의 요구사항과 구현 상세는 별도 페이지에서 읽을 수 있습니다. 두 빌드 모두 시작 폴더와 기준 앱 링크를 제공합니다. 현재 한국어 가이드에 연결되며 새 언어의 링크 문구는 해당 언어를 준비할 때 설정합니다.

## 로컬 빌드

저장소 루트에서 Python 3.12, Node.js 22.12 이상과 npm으로 실행합니다. 가이드 빌드는 현재 환경에 설정된 npm 레지스트리에서 의존성을 설치하고 MyST 테마를 받기 위해 네트워크를 사용합니다. 완성 앱과 사이트 검증에는 OpenAI API 키가 필요 없습니다.

```sh
python3.12 scripts/build_demo_zip.py
npm ci --prefix site
python3.12 site/build.py
```

ZIP을 먼저 만든 경우 `python3.12 site/build.py --demo-zip /path/to/mini-codex-complete-macos-arm64.zip`으로 지정할 수 있습니다. `--target pages` 또는 `--target sites`로 한쪽만 빌드할 수 있습니다.

| 빌드 | 산출물 | 기본 URL 경로 |
|---|---|---|
| GitHub Pages | `site/dist/pages/` | `/mini-codex-from-scratch/` |
| ChatGPT Sites | `site/dist/sites/dist/` | `/` |

로컬에서 Pages 경로를 바꾸려면 `--pages-base /new-name`을 사용합니다. 루트에서 제공하는 사이트는 `--pages-base ''`를 사용합니다.

## GitHub Pages 게시 준비

[Pages 워크플로](../.github/workflows/deploy-pages.yml)는 `mini-codex-pages-v*` 태그를 푸시했을 때 실행됩니다. 태그가 `origin/main`의 이력에 속하는지 확인하고, 해당 커밋에서 데모 ZIP과 한국어·영문 정적 가이드를 생성합니다. 한국어판은 사이트 루트에, 영문판은 `en/`에 게시합니다. GitHub Pages가 알려주는 배포 기준 경로를 사용해 산출물을 업로드합니다.

처음 게시할 때는 GitHub에서 **Settings → Pages → Source → GitHub Actions**를 선택합니다. `github-pages` 환경에 배포 제한이 있다면 해당 릴리스 태그가 허용되어야 합니다. [GitHub Pages의 사용자 지정 워크플로](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

배포하려는 변경을 `main`에 커밋하고 원격 브랜치에 올린 뒤, 게시할 커밋에 새 배포 태그를 붙입니다. 아래는 버전 이름의 예입니다. 태그 푸시가 게시를 시작합니다.

```sh
git push origin main
git tag mini-codex-pages-v1 main
git push origin refs/tags/mini-codex-pages-v1
```

## ChatGPT Sites 게시 준비

기존 Site를 Sites 소스 도우미로 열어 별도 체크아웃 경로를 받습니다. 체크아웃의 `.openai/hosting.json`은 기존 `project_id`와 `static.directory` 값 `dist`를 사용하며, `dist/`는 Git에서 제외합니다. 저장소 루트에서 완성 앱 ZIP과 가이드 의존성을 준비한 뒤 다음을 실행합니다.

```sh
python3.12 scripts/build_demo_zip.py
npm ci --prefix site
python3.12 site/prepare_sites.py --checkout /absolute/path/to/sites-checkout
```

기존 ZIP을 쓸 때는 `--demo-zip /absolute/path/to/mini-codex-complete-macos-arm64.zip`을 지정합니다. 준비 스크립트는 현재 가이드 원고를 복사한 뒤 그 복사본에서 루트 경로용 정적 사이트를 새로 빌드합니다. 기존 Site의 `dist/`와 가이드 원고를 갱신하고 `UPSTREAM-SNAPSHOT.json`에 교육 저장소 HEAD, 원고별 SHA-256, ZIP SHA-256을 남깁니다. 가이드 원고는 작업 트리의 변경도 포함하며, ZIP 생성기는 지정한 Git 커밋의 완성 앱을 사용합니다.

준비 후에는 같은 사이트의 공식 소스 도우미에서 해당 체크아웃과 체크아웃 바깥의 배포 아카이브 경로로 패키징합니다. 도우미가 반환한 소스 커밋과 아카이브로 버전을 저장하고 기존 공개 범위를 유지해 게시합니다. `prepare_sites.py`는 로컬 준비까지만 수행합니다.

## 로컬 미리보기와 테스트

GitHub Pages는 프로젝트의 경로 접두사를 포함해 미리 봅니다. 아래 명령은 저장소 루트에서 실행합니다.

```sh
preview=$(mktemp -d)
ln -s "$PWD/site/dist/pages" "$preview/mini-codex-from-scratch"
python3.12 -m http.server 4174 --bind 127.0.0.1 --directory "$preview"
```

브라우저에서 `http://127.0.0.1:4174/mini-codex-from-scratch/`을 엽니다. ChatGPT Sites용은 별도 터미널에서 아래 명령으로 띄우고 `http://127.0.0.1:4173/`을 엽니다.

```sh
python3.12 -m http.server 4173 --bind 127.0.0.1 --directory site/dist/sites/dist
```

Chromium 자동 검증은 임의의 비어 있는 포트를 쓰고 두 산출물을 직접 서빙합니다.

```sh
npm exec --prefix site -- playwright install chromium
npm test --prefix site
```

테스트는 두 빌드에서 첫 화면의 ZIP을 다운로드해 원본 SHA-256과 대조하고, 챕터 1~4를 연결 링크로 이동합니다. 21개 단계마다 브라우저 클립보드의 프롬프트를 원본과 대조하고 실행 명령, **실행 후 확인**, 직전 단계 연결을 검사합니다. 각 참고 자료에서 요구사항·구현 상세 페이지 연결, 이미지 표시와 원본 이미지의 SHA-256을 검사하고, 이전 출처 주소는 404를 반환하는지 확인합니다. 별도 ZIP이나 Pages 경로로 만들었다면 테스트에 `MINI_CODEX_DEMO_ZIP` 및 `MINI_CODEX_PAGES_BASE`를 전달합니다.

## 언어 추가

`curriculum.toml`에 챕터 순서와 단계 경로가 한 번만 정의됩니다. 기본 언어인 한국어는 `/`에 있고, 새 언어는 두 빌드에서 각각 `/en/`처럼 언어 코드에 맞는 하위 경로가 생깁니다.

1. `content/en/`에 `guide.toml`, `index.md`, `setup.md`, `desktop.md`를 작성합니다. `guide.toml`에서 UI 문구, 챕터 제목·설명, README의 실행·자동 검사 제목과 완료 기준 접두사를 번역합니다.
2. `stages_from_repo`를 끄고 `content/en/ch01-core/00-starter/README.md`와 같이 원래 챕터/단계 경로를 따라 21개 단원 문서를 둡니다. 번역한 단원별 README에 백엔드와 Tauri 실행 명령을 작성하고 `guide.toml`의 `chapter_desktop_link`와 `final_desktop_link`를 번역합니다. 장 소개와 Appendix의 실행 링크는 단원 실행 절을 가리킵니다. 한국어 README와 같이 제목, `text` 코드 블록의 프롬프트, 실행 절, `http://127.0.0.1:1420/` 브라우저 링크와 확인 절차를 유지합니다. 공통 시작점을 포함한 모든 단원의 복사용 프롬프트를 해당 README의 `text` 코드 블록에 작성합니다.
3. 두 빌드를 다시 생성합니다. 둘 이상의 언어를 함께 빌드하면 각 홈에서 다른 언어의 홈으로 이동하는 링크가 표시됩니다. 앱 스냅샷과 ZIP 생성기는 공유하며, 번역이 준비된 언어만 공개 빌드에 포함합니다.

GitHub Pages 배포 워크플로는 `--include-preview-locales`로 한국어판과 영문판을 함께 빌드합니다. 로컬 기본 빌드와 ChatGPT Sites 기본 빌드에는 한국어판이 포함됩니다. Pages 배포와 같은 언어 구성을 로컬에서 미리 보려면 `python3.12 site/build.py --target pages --include-preview-locales`를 실행합니다. `site/dist/`, `site/node_modules/`와 완성 앱 ZIP은 생성물입니다.
