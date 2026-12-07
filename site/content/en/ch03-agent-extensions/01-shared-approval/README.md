# Prep · Shared approval and budget protection

## Starting point and preparation

- **Starting point** · Hosted review and local patch confirmation work. Registered app operations cannot yet request manual approval.
- **Preparation** · Use the supplied synthetic unittest only in the temporary project copy. Prepare approve, deny, cancel, expiry, and reconnect scenarios and count executions.
- **Files to review** · `tests/e2e/fixtures/approval-demo.py`, `playwright.local-tools.config.ts`, `playwright.budget.config.ts`, `playwright.approval.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch03-agent-extensions/01-shared-approval/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use the supplied synthetic unittest only in the temporary project copy. Prepare approve, deny, cancel, expiry, and reconnect scenarios and count executions. Review `tests/e2e/fixtures/approval-demo.py`, `playwright.local-tools.config.ts`, `playwright.budget.config.ts`, `playwright.approval.config.ts`.

Add manual approval for the registered run_project_tests operation in the trusted synthetic project. Use one Approval and review entry point with separate hosted review and app operation sections. Preserve both hosted choices. Offer local tests only when enabled and always require user approval. Keep hosted and local execution options mutually exclusive; changing the popover alone must not submit, approve, or execute a test. Persist pending decisions and enforce waiting time, cancellation, recovery, and budget limits.

Complete the lesson when these checks pass: Only an approved request runs once. Denial, expiry, or cancellation makes zero local runs and reconnect never runs it again.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.local-tools.config.ts --project=ko-1160 --project=en-1160, npx playwright test --config playwright.budget.config.ts --project=ko-1160 --project=en-1160, npx playwright test --config playwright.approval.config.ts --project=ko-1160 --project=en-1160. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Copy the bundled approval test into the temporary demo-api project as the fixture command shows. Review that file and save the snapshot, enable the trusted local test, and request approval. Approve one fixture, then test denial, cancellation, and expiry as separate fixtures. Reload the approved conversation and check the execution count.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Request only the registered run_project_tests once in the bundled synthetic project. Verify zero executions while awaiting approval. Approve only that expected Tauri request and verify one execution. Leave any unexpected request unapproved and record the reason.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · Only an approved request runs once. Denial, expiry, or cancellation makes zero local runs and reconnect never runs it again.

## Run the app from this folder

Open two terminals in the personal app folder. In the first, start the fixture backend. Stop any previously running app servers first.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-fixture.txt
unset OPENAI_API_KEY
fixture_dir=$(mktemp -d)
cp -R examples/workspace/demo-api "$fixture_dir/demo-api"
cp tests/e2e/fixtures/approval-demo.py "$fixture_dir/demo-api/tests/test_approval_demo.py"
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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Copy the bundled approval test into the temporary demo-api project as the fixture command shows. Review that file and save the snapshot, enable the trusted local test, and request approval. Approve one fixture, then test denial, cancellation, and expiry as separate fixtures. Reload the approved conversation and check the execution count.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Request only the registered run_project_tests once in the bundled synthetic project. Verify zero executions while awaiting approval. Approve only that expected Tauri request and verify one execution. Leave any unexpected request unapproved and record the reason.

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
npx playwright test --config playwright.local-tools.config.ts --project=ko-1160 --project=en-1160
npx playwright test --config playwright.budget.config.ts --project=ko-1160 --project=en-1160
npx playwright test --config playwright.approval.config.ts --project=ko-1160 --project=en-1160
```
