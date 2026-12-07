# Coding 4 · Steering and local patches

## Starting point and preparation

- **Starting point** · Hosted coding and review selection work. Local patch review, apply, and restore are absent.
- **Preparation** · Use only a temporary copy of the synthetic project. Prepare a patch fixture and compare file hashes before and after each action.
- **Files to review** · `examples/workspace/demo-api`, `requirements-fixture.txt`, `playwright.patch.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch02-coding-agent/05-steering-local-patch/screenshots/screen.jpg).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use only a temporary copy of the synthetic project. Prepare a patch fixture and compare file hashes before and after each action. Review `examples/workspace/demo-api`, `requirements-fixture.txt`, `playwright.patch.config.ts`.

Attach additional coding instructions to the active hosted Turn, and distinguish receipt from application. Retrieve the proposed patch and compare it with the baseline snapshot. Require a current diff review and separate user confirmation before local apply or restore. Verify zero writes on cancellation and exact original bytes after restore.

Complete the lesson when these checks pass: Steering receipt and application are distinct. Cancel makes zero writes, and restore returns the original bytes.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.patch.config.ts --project=ko-1160 --project=en-1160. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Confirm a snapshot of the temporary project, enable hosted coding, and send /coding-steering. While it runs, ask it to change only app.py while preserving greeting(name). Open change review, recheck, cancel Apply locally once, then confirm apply and restore the base files.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 2 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Ask the synthetic hosted project to add a function description and run tests while preserving behavior. Add at most one instruction during the Run to summarize changes and leave local files untouched. Check the same Turn and retrieved changes. Limit apply and restore to the temporary example copy.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · Steering receipt and application are distinct. Cancel makes zero writes, and restore returns the original bytes.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Confirm a snapshot of the temporary project, enable hosted coding, and send /coding-steering. While it runs, ask it to change only app.py while preserving greeting(name). Open change review, recheck, cancel Apply locally once, then confirm apply and restore the base files.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 2 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Ask the synthetic hosted project to add a function description and run tests while preserving behavior. Add at most one instruction during the Run to summarize changes and leave local files untouched. Check the same Turn and retrieved changes. Limit apply and restore to the temporary example copy.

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
npx playwright test --config playwright.patch.config.ts --project=ko-1160 --project=en-1160
```
