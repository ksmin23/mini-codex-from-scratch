# Capstone 3 · Inline feedback on code changes

## Starting point and preparation

- **Starting point** · Patch review, explicit local application, and long-work verification work. A diff-line comment cannot yet create a follow-up Run.
- **Preparation** · Use a temporary copy of the synthetic project. Test stale comment anchors, repeated request IDs, and cancellation before a write.
- **Files to review** · `examples/workspace/demo-api`, `tests/e2e/fixtures/mcp.toml`, `playwright.inline-feedback.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch04-agent-capstone/03-inline-change-feedback/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use a temporary copy of the synthetic project. Test stale comment anchors, repeated request IDs, and cancellation before a write. Review `examples/workspace/demo-api`, `tests/e2e/fixtures/mcp.toml`, `playwright.inline-feedback.config.ts`.

Save comments on old or new diff lines. When a new patch makes an anchor stale, require choosing and confirming a current line before follow-up review. Bind the reviewed inline comment to the live next Run and deduplicate the request ID. Keep the final local-write confirmation separate. Verify cancel leaves the copied files intact and restore returns the original bytes.

Complete the lesson when these checks pass: Only a reconfirmed location produces one follow-up Run. Cancel writes nothing and an applied patch can be restored.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.inline-feedback.config.ts --project=ko-900 --project=en-900 --project=ko-1160 --project=en-1160. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Confirm a temporary snapshot containing only app.py. Enable saved snapshot and hosted coding, request a change, and comment on a diff line. Request a new patch from that same snapshot, confirm the comment's new location, and submit for follow-up review. Verify one Run. Recheck local changes, cancel one application, then confirm and restore on the temporary copy only.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 2 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. If there is no existing synthetic patch, ask to add a readiness function while preserving health behavior. Send one inline follow-up requesting a short readiness docstring. Check the diff anchor and linked Run. Verify cancel, apply, and restore only on the temporary synthetic copy. For the final debug bundle check, reopen the existing result with no new input.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · Only a reconfirmed location produces one follow-up Run. Cancel writes nothing and an applied patch can be restored.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Confirm a temporary snapshot containing only app.py. Enable saved snapshot and hosted coding, request a change, and comment on a diff line. Request a new patch from that same snapshot, confirm the comment's new location, and submit for follow-up review. Verify one Run. Recheck local changes, cancel one application, then confirm and restore on the temporary copy only.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 2 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. If there is no existing synthetic patch, ask to add a readiness function while preserving health behavior. Send one inline follow-up requesting a short readiness docstring. Check the diff anchor and linked Run. Verify cancel, apply, and restore only on the temporary synthetic copy. For the final debug bundle check, reopen the existing result with no new input.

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
npx playwright test --config playwright.inline-feedback.config.ts --project=ko-900 --project=en-900 --project=ko-1160 --project=en-1160
```
