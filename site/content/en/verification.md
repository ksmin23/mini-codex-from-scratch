# English guide preview verification

The English preview covers all 21 lessons, workspace setup, and the desktop appendix. Both languages use the same app folders and demo ZIP. The preview is available with the local opt-in and excluded from both default deployment builds.

## Reproduce the checks

From the repository root, prepare the demo ZIP and install the locked site dependencies as described in the [site build guide](../../README.md#로컬-빌드). Then run:

```sh
python3.12 site/build.py --include-preview-locales
MINI_CODEX_EXPECT_ENGLISH_PREVIEW=1 npm test --prefix site
python3.12 site/build.py
MINI_CODEX_EXPECT_ENGLISH_PREVIEW=0 npm test --prefix site
```

When reusing a ZIP outside the default location, pass its path with `--demo-zip` to the builds and `MINI_CODEX_DEMO_ZIP` to the tests. The second build replaces the preview artifacts with the default output.

## Initial pilot results · 2026-12-07

| Build target | English preview route | Language switching | English run instructions and first-click prompt copy | Default output |
| --- | --- | --- | --- | --- |
| GitHub Pages | `/mini-codex-app/en/` | Korean → English → Korean | Passed for the shared starter and Lab 01 | Korean only |
| ChatGPT Sites | `/en/` | Korean → English → Korean | Passed for the shared starter and Lab 01 | Korean only |

The browser tests opened the English setup and desktop pages, checked both lessons' fixture and Tauri commands, and verified the live backend command and Tauri verification section in Lab 01. One click copied each English prompt exactly as authored, including whitespace and line breaks. The Korean 21-lesson suite ran in both build modes. All four browser tests passed in each mode.

These checks ran against locally served web builds. The app source and existing Korean READMEs were unchanged. Tauri app execution, live API calls, and publication were outside this verification.

## Full English preview results

| Build target | English lesson pages and links | Execution instructions and first-click copy | Default output |
| --- | --- | --- | --- |
| GitHub Pages | 21/21 | 21/21 | Korean only |
| ChatGPT Sites | 21/21 | 21/21 | Korean only |

Browser checks covered the language round trip, chapter navigation, starting and reference folders, previous lessons, reference screenshot links, command blocks, and exact first-click prompt copy. The 19 new English lessons preserve the Korean guides' shell and TOML blocks. The run guides retain both the 17 live-check lessons and the four fixture-only lessons. All four browser tests passed in each build mode.

The local preview uses the existing reference screenshots. This check verified the rendered guides and clipboard behavior. It did not start the desktop exercise apps, make live API calls, or publish either website.
