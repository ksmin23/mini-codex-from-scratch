# Advanced 3 · Read-only delegation

## Starting point and preparation

- **Starting point** · The long-work fixture can recover from the same DB. There is no separate research child Run.
- **Preparation** · Extend the MCP fixture with synthetic child research and synthesized parent results. Add cancel, late usage, and deduplication cases.
- **Files to review** · `tests/e2e/fixtures/mcp.toml`, `playwright.delegation.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch03-agent-extensions/05-readonly-delegation/screenshots/screen.jpg).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Extend the MCP fixture with synthetic child research and synthesized parent results. Add cancel, late usage, and deduplication cases. Review `tests/e2e/fixtures/mcp.toml`, `playwright.delegation.config.ts`.

Delegate to one read-only documentation research role. Link the parent and child Runs and Sessions and preserve the child's separate Session. Retrieve evidence in the parent and display synthesis, sources, and usage. Define cancellation and usage aggregation so late usage or a cancel race never starts a second child or double-counts usage.

Complete the lesson when these checks pass: A separate child Session is connected to the parent's synthesis, and cancellation or delayed usage does not duplicate the delegation.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.delegation.config.ts --project=ko-900 --project=en-900. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Choose only OpenAI Docs in a new conversation, enable documentation delegation, and ask for a public docs comparison. Check parent and child linkage, citations, and usage.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Delegate one short question about the role of an Agents API Session in official OpenAI docs and ask for one source. Compare the child Session, parent result, citation, and usage. Use fixtures to repeat cancellation and late-usage checks.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · A separate child Session is connected to the parent's synthesis, and cancellation or delayed usage does not duplicate the delegation.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Choose only OpenAI Docs in a new conversation, enable documentation delegation, and ask for a public docs comparison. Check parent and child linkage, citations, and usage.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Delegate one short question about the role of an Agents API Session in official OpenAI docs and ask for one source. Compare the child Session, parent result, citation, and usage. Use fixtures to repeat cancellation and late-usage checks.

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
npx playwright test --config playwright.delegation.config.ts --project=ko-900 --project=en-900
```
