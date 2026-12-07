# Prep · Save and recover long-running work

## Starting point and preparation

- **Starting point** · MCP and Skills are selectable. Long-work state and same-DB recovery are absent.
- **Preparation** · Reuse SQLite and synthetic inputs. Prepare state-card and restart tests in isolation, using a fresh DB per scenario and the same DB for both starts in restart tests.
- **Files to review** · `tests/e2e/fixtures/empty.toml`, `playwright.foundation.config.ts`, `playwright.foundation-recovery.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch03-agent-extensions/04-long-work-foundation/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Reuse SQLite and synthetic inputs. Prepare state-card and restart tests in isolation, using a fresh DB per scenario and the same DB for both starts in restart tests. Review `tests/e2e/fixtures/empty.toml`, `playwright.foundation.config.ts`, `playwright.foundation-recovery.config.ts`.

Persist goals, execution intent, reservations, deadlines, and budgets for reuse by later execution paths. Add a fixture state card for pause, cancellation, deadline, unknown usage, and blocked resume. Recover the state on restart. Prevent a new execution when one is active or its result is unknown.

Complete the lesson when these checks pass: State, reservations, and deadlines survive a restart. An active or unresolved execution prevents another Run.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.foundation.config.ts --project=ko-900 --project=en-900, npx playwright test --config playwright.foundation-recovery.config.ts --project=ko-900 --project=en-900. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Choose a scenario in the long-work foundation fixture card, exercise deadline, cancellation, and unknown usage, then restart the backend and reopen the UI on the same temporary DB. Verify next execution stays blocked where required.

Use Tauri fixture mode only in this lesson. The live model input limit is zero. Record live API and live Tauri verification as not applicable.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · State, reservations, and deadlines survive a restart. An active or unresolved execution prevents another Run.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Choose a scenario in the long-work foundation fixture card, exercise deadline, cancellation, and unknown usage, then restart the backend and reopen the UI on the same temporary DB. Verify next execution stays blocked where required.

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
npx playwright test --config playwright.foundation.config.ts --project=ko-900 --project=en-900
npx playwright test --config playwright.foundation-recovery.config.ts --project=ko-900 --project=en-900
```
