# Prep · Approval UX

## Starting point and preparation

- **Starting point** · Hosted coding uses a fixed automated review option with no separate menu.
- **Preparation** · Use the existing synthetic project and prepare checks for both requested review modes, reached, error, and unconfirmed states.
- **Files to review** · `examples/workspace/demo-api`, `requirements-fixture.txt`, `playwright.approval.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch02-coding-agent/04-approval-ux/screenshots/screen.jpg).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use the existing synthetic project and prepare checks for both requested review modes, reached, error, and unconfirmed states. Review `examples/workspace/demo-api`, `requirements-fixture.txt`, `playwright.approval.config.ts`.

Place a dedicated review selection in the composer, separate from model settings. Support Approve for me and automated review off. Wire both to the hosted request. Present what was requested and what the server confirmed as different fields; surface any errors and simplify the Run card. Leave local-apply confirmation to Coding 4.

Complete the lesson when these checks pass: Both review options are selectable, and the Run card accurately shows the requested option and actual confirmation state.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.approval.config.ts --project=ko-1160 --project=en-1160. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Confirm a snapshot of the temporary project. Enable snapshot use and hosted coding. Open the review mode selector and send separate fixture Runs for both options; compare the request with the confirmed Run state.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Select one permitted hosted review option and ask for the bundled project's test results. Verify the applied review indicator. Test both options and error or unconfirmed states with fixtures.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · Both review options are selectable, and the Run card accurately shows the requested option and actual confirmation state.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Confirm a snapshot of the temporary project. Enable snapshot use and hosted coding. Open the review mode selector and send separate fixture Runs for both options; compare the request with the confirmed Run state.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Select one permitted hosted review option and ask for the bundled project's test results. Verify the applied review indicator. Test both options and error or unconfirmed states with fixtures.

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
npx playwright test --config playwright.approval.config.ts --project=ko-1160 --project=en-1160
```
