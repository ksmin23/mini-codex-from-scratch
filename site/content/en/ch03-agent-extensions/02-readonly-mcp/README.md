# Advanced 1 · Connect read-only MCP

## Starting point and preparation

- **Starting point** · Manual approval and wait limits work. A conversation cannot yet select a read-only MCP tool.
- **Preparation** · Prepare a TOML for only the OpenAI Docs search tool, along with synthetic results and local fixtures.
- **Files to review** · `tests/e2e/fixtures/mcp.toml`, `playwright.mcp.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch03-agent-extensions/02-readonly-mcp/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Prepare a TOML for only the OpenAI Docs search tool, along with synthetic results and local fixtures. Review `tests/e2e/fixtures/mcp.toml`, `playwright.mcp.config.ts`.

Let a conversation select its registered read-only docs MCP for the next Run and attach only that tool to live execution. Distinguish configuration verification, tool calls, sources, empty results, failures, and cancellation in work history. Reconnect or cancel without redispatching user input.

Complete the lesson when these checks pass: The selected tool's simulated search and source are visible, and cancellation and reconnect do not duplicate input.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.mcp.config.ts --project=ko-900 --project=en-900. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Select OpenAI Docs for a new conversation, request a documentation search, and inspect the synthetic tool event and source on the completed Run.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Use only the OpenAI Docs search registration in the live TOML below. Ask once for the role of an Agents API Session with an official source. Verify the registered configuration, search, and citation display.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · The selected tool's simulated search and source are visible, and cancellation and reconnect do not duplicate input.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Select OpenAI Docs for a new conversation, request a documentation search, and inspect the synthetic tool event and source on the completed Run.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Use only the OpenAI Docs search registration in the live TOML below. Ask once for the role of an Agents API Session with an official source. Verify the registered configuration, search, and citation display.

```toml
[mcp_servers.openai_docs]
url = "https://developers.openai.com/mcp"
enabled = true
enabled_tools = ["search_openai_docs"]
```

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
npx playwright test --config playwright.mcp.config.ts --project=ko-900 --project=en-900
```
