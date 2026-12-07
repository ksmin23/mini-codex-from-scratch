# Capstone 1 · Automatic goal continuation (validation only)

## Starting point and preparation

- **Starting point** · Saved goals advance only when the user explicitly runs the next step. There is no opt-in for automatic continuation.
- **Preparation** · Stop the prior backend. Prepare a separate temporary DB for the validation-only fixture and explicitly pass --goal-auto-fixture. Reuse a DB only for restart cases.
- **Files to review** · `tests/e2e/fixtures/mcp.toml`, `playwright.g2.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch04-agent-capstone/01-g2-validation/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Stop the prior backend. Prepare a separate temporary DB for the validation-only fixture and explicitly pass --goal-auto-fixture. Reuse a DB only for restart cases. Review `tests/e2e/fixtures/mcp.toml`, `playwright.g2.config.ts`.

Enable one automatic follow-up in the validation-only fixture after a valid first result and progress evidence, and only after an explicit user grant. Keep it in the same Goal and Session. Block submission if consent is revoked, the proposal repeats, there is no progress, results are unknown, or restart would resend the follow-up. Keep automatic continuation off in both live mode and the default fixture. Do not call the live API.

Complete the lesson when these checks pass: After opt-in and evidence of progress, there is exactly one follow-up Turn in the same Session. Revocation, repetition, no progress, uncertain outcomes, and restart prevent additional submissions.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.g2.config.ts --project=ko --project=en. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. In the default fixture check that Continue remains manual. Stop that backend, launch the dedicated fixture from the command below, create a new goal, run the first step, then allow one automatic follow-up. Confirm a single Run in the same Session. Test revoke and restart separately.

Use Tauri fixture mode only in this lesson. The live model input limit is zero. Record live API and live Tauri verification as not applicable.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · After opt-in and evidence of progress, there is exactly one follow-up Turn in the same Session. Revocation, repetition, no progress, uncertain outcomes, and restart prevent additional submissions.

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
  --config tests/e2e/fixtures/mcp.toml --sqlite-home "$fixture_dir/db" \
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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. In the default fixture check that Continue remains manual. Stop that backend, launch the dedicated fixture from the command below, create a new goal, run the first step, then allow one automatic follow-up. Confirm a single Run in the same Session. Test revoke and restart separately.

For automatic continuation, stop the default fixture and start the validation-only fixture with a separate temporary DB:

```sh
g2_dir=$(mktemp -d)
python3 backend/src/mini_codex_backend/server.py --fixture --goal-auto-fixture \
  --config tests/e2e/fixtures/mcp.toml --sqlite-home "$g2_dir/db"
```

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
npx playwright test --config playwright.g2.config.ts --project=ko --project=en
```
