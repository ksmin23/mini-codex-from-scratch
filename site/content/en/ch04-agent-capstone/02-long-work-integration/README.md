# Capstone 2 · Integrate delegation, continuation, and recovery

## Starting point and preparation

- **Starting point** · Delegation and explicit goal continuation work separately. There is no integrated restart verification.
- **Preparation** · Keep app behavior and add an isolated integration fixture and launcher that controls the interruption point. Test each recovery boundary with the same DB across processes.
- **Files to review** · `tests/e2e/fixtures/mcp.toml`, `tests/support/long-work/serve_fixture.py`, `playwright.long-work-integration.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch04-agent-capstone/02-long-work-integration/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Keep app behavior and add an isolated integration fixture and launcher that controls the interruption point. Test each recovery boundary with the same DB across processes. Review `tests/e2e/fixtures/mcp.toml`, `tests/support/long-work/serve_fixture.py`, `playwright.long-work-integration.config.ts`.

Keep the existing live read-only paths. Test a handoff from user-reviewed delegation results and sources into a new manually continued goal, and test direct continuation separately. Preserve constraints, decisions, and file references into the next Run. Cover cancellation, unknown usage, and exhausted budgets for both lanes. Restart the backend process on the same DB and distinguish definitely unsent Runs, which can resume explicitly once, from unknown outcomes, which must never be resent. Disable automatic continuation and Session switching during verification.

Complete the lesson when these checks pass: Only user-reviewed results and sources transfer. Constraints, decisions, and references survive both paths. Cancellation, missing usage, and exceeded budgets block further execution. Only a definitely unsent Run resumes once after restart.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.long-work-integration.config.ts --project=ko --project=en. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Run the dedicated integration Playwright fixture. Compare reviewed handoff and direct continuation, then stop and restart the actual fixture process using the same DB. Verify one resume for a definitely unsent Run and zero resend for an unknown outcome.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 3 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Delegate one public OpenAI docs question about Sessions. After user review, carry the sources and constraints into a new goal, start it, then continue explicitly once. Check the same Session and preserved references. Use fixtures for direct-path comparison and injected interruption, unknown outcome, and deduplication checks. Keep automatic continuation off.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · Only user-reviewed results and sources transfer. Constraints, decisions, and references survive both paths. Cancellation, missing usage, and exceeded budgets block further execution. Only a definitely unsent Run resumes once after restart.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Run the dedicated integration Playwright fixture. Compare reviewed handoff and direct continuation, then stop and restart the actual fixture process using the same DB. Verify one resume for a definitely unsent Run and zero resend for an unknown outcome.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 3 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Delegate one public OpenAI docs question about Sessions. After user review, carry the sources and constraints into a new goal, start it, then continue explicitly once. Check the same Session and preserved references. Use fixtures for direct-path comparison and injected interruption, unknown outcome, and deduplication checks. Keep automatic continuation off.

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
npx playwright test --config playwright.long-work-integration.config.ts --project=ko --project=en
```
