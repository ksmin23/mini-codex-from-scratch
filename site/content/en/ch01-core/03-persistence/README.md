# Lab 02 · Save conversations and projects

## Starting point and preparation

- **Starting point** · Streaming and per-Run options work. Conversation history is lost when the backend restarts.
- **Preparation** · Use standard-library SQLite with an isolated temporary DB. Reuse its path for the second launch in restart checks.
- **Files to review** · `tests/e2e/fixtures/empty.toml`, `tests/e2e/lab02.spec.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch01-core/03-persistence/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use standard-library SQLite with an isolated temporary DB. Reuse its path for the second launch in restart checks. Review `tests/e2e/fixtures/empty.toml`, `tests/e2e/lab02.spec.ts`.

Persist projects, Conversations, Runs, selections, submitted options, and remote Session and Turn references in SQLite. Let the user create and select a project and start a conversation in it. Restore the selected project and conversation and their Run history after restarting on the same DB. Keep the dark theme and composer popover in the same position. Reconnect or restart without resubmitting accepted inputs.

Complete the lesson when these checks pass: The same DB restores project and conversation selections, the correct Runs for each conversation, and the options saved at submission.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:e2e. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Create a project and a conversation in it. Choose options in the popover, submit, and restart the backend with the same DB. Check the selected project, conversation, and Run history.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Send one short prompt in a project conversation. Restart the backend and Tauri using the same isolated live DB, then verify the same Run, reply, and remote references with zero new submissions.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · The same DB restores project and conversation selections, the correct Runs for each conversation, and the options saved at submission.

## Run the app from this folder

Open two terminals in the personal app folder. In the first, start the fixture backend. Stop any previously running app servers first.

```sh
practice_dir=$(mktemp -d)
python3 backend/src/mini_codex_backend/server.py --fixture \
  --config tests/e2e/fixtures/empty.toml --sqlite-home "$practice_dir/db"
```

In the second terminal, install dependencies with `npm ci`. Keep the fixture backend running while you choose one frontend. For the browser:

```sh
npm run dev
```

For the desktop app, prepare the Rust and Tauri build tools. Stop the browser Vite server first if it is running. The command starts Vite and the native Mini-Codex window:

```sh
npm run tauri -- dev
```

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Create a project and a conversation in it. Choose options in the popover, submit, and restart the backend with the same DB. Check the selected project, conversation, and Run history.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Send one short prompt in a project conversation. Restart the backend and Tauri using the same isolated live DB, then verify the same Run, reply, and remote references with zero new submissions.

Close the desktop window and stop both terminals' app processes with `Ctrl+C` before switching lessons. Reuse the same DB for restart checks and use a fresh one for independent cases.

## Automated checks

Run these checks in the personal app folder. Stop manually started servers before Playwright runs and use the fixture virtual environment if the commands require it.

```sh
npm test
npm run build
```

```sh
npx playwright install chromium
npm run test:e2e
```
