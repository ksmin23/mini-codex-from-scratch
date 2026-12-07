# Advanced 4 · Save a goal and continue it manually

## Starting point and preparation

- **Starting point** · Read-only delegation works. The UI cannot yet save and explicitly continue a goal.
- **Preparation** · Add a two-step goal to the existing SQLite and MCP fixtures. Cover recovery, missing usage, and each budget boundary.
- **Files to review** · `tests/e2e/fixtures/mcp.toml`, `playwright.goals.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch03-agent-extensions/06-persistent-goals/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Add a two-step goal to the existing SQLite and MCP fixtures. Cover recovery, missing usage, and each budget boundary. Review `tests/e2e/fixtures/mcp.toml`, `playwright.goals.config.ts`.

Store the goal, completion criteria, constraints, and budget in an empty conversation. Limit tools to read-only OpenAI Docs. Send the next step only on explicit user action as a new Turn in the same Session. Restore saved state without automatic input. Block continuation when results are unknown, usage is missing, or a limit has been reached. Keep automatic continuation off.

Complete the lesson when these checks pass: The goal restores without new input. Explicit Continue can complete a second distinct Turn in the same Session only when results, usage, and budget are confirmed.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.goals.config.ts --project=ko-900 --project=en-900. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Save a public-documentation goal and criteria in a new conversation, start the first step, and reload or reopen the UI. Confirm there is no automatic Run, then run the next step explicitly and confirm goal completion when the same Session finishes.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Check that Tauri can be controlled before starting the timed live validation. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 2 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Before the clock starts, confirm Tauri control and keep its window open while stopping the fixture. Use the dedicated TOML and a fresh live DB shown below. In [mini_codex.compaction] set async = false for this check only and confirm false in the Session creation event. Set run_timeout_seconds = 110, run_token_limit = 120000, session_token_limit = 120000, session_spend_limit_cents = 50, and max_session_inputs = 2. Allow only search_openai_docs and do not use Steering. Set a goal to verify the roles of Agents API Session and Turn in two steps using official OpenAI docs. Run step one once, then continue once only if it completed with an official source and recorded usage. Confirm two distinct completed Turns on the same Session, check the second source and usage, and mark the goal complete. Record input counts, observed tokens, and confirmed spending limit; report spending as unknown if absent. Keep automatic continuation disabled and stop the live backend before Capstone 1.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · The goal restores without new input. Explicit Continue can complete a second distinct Turn in the same Session only when results, usage, and budget are confirmed.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Save a public-documentation goal and criteria in a new conversation, start the first step, and reload or reopen the UI. Confirm there is no automatic Run, then run the next step explicitly and confirm goal completion when the same Session finishes.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 2 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Before the clock starts, confirm Tauri control and keep its window open while stopping the fixture. Use the dedicated TOML and a fresh live DB shown below. In [mini_codex.compaction] set async = false for this check only and confirm false in the Session creation event. Set run_timeout_seconds = 110, run_token_limit = 120000, session_token_limit = 120000, session_spend_limit_cents = 50, and max_session_inputs = 2. Allow only search_openai_docs and do not use Steering. Set a goal to verify the roles of Agents API Session and Turn in two steps using official OpenAI docs. Run step one once, then continue once only if it completed with an official source and recorded usage. Confirm two distinct completed Turns on the same Session, check the second source and usage, and mark the goal complete. Record input counts, observed tokens, and confirmed spending limit; report spending as unknown if absent. Keep automatic continuation disabled and stop the live backend before Capstone 1.

```sh
live_dir=$(mktemp -d)
cat > "$live_dir/config.toml" <<'TOML'
[mini_codex.compaction]
async = false

[mini_codex.budget]
run_timeout_seconds = 110
run_token_limit = 120000
session_token_limit = 120000
session_spend_limit_cents = 50
max_session_inputs = 2

[mcp_servers.openai_docs]
url = "https://developers.openai.com/mcp"
enabled = true
enabled_tools = ["search_openai_docs"]
TOML

uv run --project backend --locked python backend/src/mini_codex_backend/server.py \
  --config "$live_dir/config.toml" --sqlite-home "$live_dir/db"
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
npx playwright test --config playwright.goals.config.ts --project=ko-900 --project=en-900
```
