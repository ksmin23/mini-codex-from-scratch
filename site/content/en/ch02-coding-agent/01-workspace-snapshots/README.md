# Coding 1 · Local folders and snapshots

## Starting point and preparation

- **Starting point** · Projects and conversations persist, with document and CSV Runs. Local folders cannot yet be connected.
- **Preparation** · Use pathspec==0.12.1 in the fixture virtual environment and a temporary copy of the synthetic Python project. If test:types is absent, add a TypeScript configuration that includes Playwright config and tests and wire the npm script. Use the virtual environment's Python in Playwright.
- **Files to review** · `requirements-fixture.txt`, `examples/workspace/demo-api`, `tests/e2e/fixtures/empty.toml`, `playwright.workspace.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch02-coding-agent/01-workspace-snapshots/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use pathspec==0.12.1 in the fixture virtual environment and a temporary copy of the synthetic Python project. If test:types is absent, add a TypeScript configuration that includes Playwright config and tests and wire the npm script. Use the virtual environment's Python in Playwright. Review `requirements-fixture.txt`, `examples/workspace/demo-api`, `tests/e2e/fixtures/empty.toml`, `playwright.workspace.config.ts`.

Add project-scoped local folder selection and file-scope review. Show ignore rules and exclusion reasons. Confirm and save only the selected files as a local snapshot. In fixture browsers use the fixture folder chooser; in Tauri support the native folder picker. Keep the existing live chat path. Save locally without sending or executing the files.

Complete the lesson when these checks pass: The snapshot contains only the reviewed selection and the original workspace bytes remain unchanged.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.workspace.config.ts --project=ko-1160 --project=en-1160. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Create a project and pick the temporary demo-api copy. Use the fixture folder chooser in the browser or the native picker in Tauri. Review the file scope, inspect the list, confirm the snapshot, and verify the selected files; no upload or execution takes place.

Use Tauri fixture mode only in this lesson. The live model input limit is zero. Record live API and live Tauri verification as not applicable.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · The snapshot contains only the reviewed selection and the original workspace bytes remain unchanged.

## Run the app from this folder

Open two terminals in the personal app folder. In the first, start the fixture backend. Stop any previously running app servers first.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-fixture.txt
unset OPENAI_API_KEY
fixture_dir=$(mktemp -d)
cp -R examples/workspace/demo-api "$fixture_dir/demo-api"
python3 backend/src/mini_codex_backend/server.py --fixture \
  --config tests/e2e/fixtures/empty.toml --sqlite-home "$fixture_dir/db" \
  --workspace-fixture-root "$fixture_dir/demo-api"
```

In the second terminal, install dependencies with `npm ci`. Keep the fixture backend running while you choose one frontend. For the browser:

```sh
npm run dev
```

For the desktop app, prepare the Rust and Tauri build tools. Stop the browser Vite server first if it is running. The command starts Vite and the native Mini-Codex window:

```sh
npm run tauri -- dev
```

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Create a project and pick the temporary demo-api copy. Use the fixture folder chooser in the browser or the native picker in Tauri. Review the file scope, inspect the list, confirm the snapshot, and verify the selected files; no upload or execution takes place.

### Desktop fixture verification

Verify this lesson in Tauri with the fixture backend. The live input budget is zero.

Close the desktop window and stop both terminals' app processes with `Ctrl+C` before switching lessons. Reuse the same DB for restart checks and use a fresh one for independent cases.

## Automated checks

Run these checks in the personal app folder. Stop manually started servers before Playwright runs and use the fixture virtual environment if the commands require it.

```sh
npm ci
npm test
npm run build
npm run test:types
```

```sh
. .venv/bin/activate
npx playwright install chromium
npx playwright test --config playwright.workspace.config.ts --project=ko-1160 --project=en-1160
```
