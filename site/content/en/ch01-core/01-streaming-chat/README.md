# Lab 01 · Streaming chat

## Starting point and preparation

- **Starting point** · The shared starter displays a complete fixture Markdown answer with no Stop control or Run ID.
- **Preparation** · Add Playwright and the Node types as dev dependencies, update the npm lockfile, and prepare the empty fixture configuration and streaming and reconnect tests. Install the matching Chromium build when using Playwright for the first time or after an update.
- **Files to review** · `backend/pyproject.toml`, `backend/uv.lock`, the live backend adapter, `package.json`, `package-lock.json`, `tests/e2e/fixtures/empty.toml`, `playwright.config.ts`, and `playwright.lifecycle.config.ts`.
- **Reference screen** · [Lab 01 screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch01-core/01-streaming-chat/screenshots/screen.png).

```text
Implement this lesson in the current personal working folder. Use this prompt as the lesson specification. Read the existing README and AGENTS.md if present. Keep the dark theme, sidebar, conversation-only scrolling, fixed composer, blue Send button, and Korean and English UI. Use the reference screenshot during implementation and compare the reference code after the lesson.

Check the starting app for a complete fixture Markdown reply with no Stop control and no Run ID. If this folder already has fixture streaming or later lessons, preserve the UI, SQLite behavior, and tests, and fill in only missing live behavior. Report any other starting-point mismatch before editing. Continue in this folder and implement the changes directly.

Add separate IDs for each Conversation and Run. Keep Runs and partial replies in memory and add start, status, event subscription, and stop paths. Append fixture chunks in order to one Markdown reply. Reconnect after reload without duplicating a Run or message. Reusing a request ID must return the original Run. Provide the /markdown-slow, /markdown-stop, and /fixture-error fixtures. Keep input validation and loopback and Origin restrictions. Read model and mini_codex.request_timeout_seconds from config.toml, use defaults when it is absent, and report invalid configuration before starting a Run. SQLite persistence across backend restarts is covered in Lab 02.

Add a live OpenAI Agents API path in the same app. Pin a compatible OpenAI Python SDK in backend/pyproject.toml and generate backend/uv.lock. Use OPENAI_API_KEY first and fall back to .env.local in the app root. Keep the key backend-only. Report missing credentials, authentication, access, and configuration errors without silently switching to fixtures. Expose the mode and any configuration error through /api/health.

In live mode, create a managed Session for the first question and stream the answer. Submit follow-up questions in the same Conversation as new Turns in that Session. Associate the Session and Turn IDs with the app Run and update partial and final Markdown and state from real events. Restore the received reply after reconnect without resending input. Send Stop to the corresponding remote Turn and explicitly show pending confirmation or an unknown result when the final remote state is unclear.

Add or update Playwright, Node types, the npm lockfile, tests/e2e/fixtures/empty.toml, playwright.config.ts, and playwright.lifecycle.config.ts. Run npm test, npm run build, npx playwright test --config playwright.config.ts, and npx playwright test --config playwright.lifecycle.config.ts. Install Chromium if needed. Use synthetic fixture data to check mid-stream reload, stop followed by reload, error followed by another question, duplicate request IDs, language switching without losing the conversation, and missing or invalid configuration. Start the fixture backend and open the actual Tauri window with npm run tauri -- dev. Compare the reference layout and verify the partial reply, Stop, and reconnection with /markdown-slow and /markdown-stop.

After the automated checks and Tauri fixture pass, switch to the live backend only if the backend can use OPENAI_API_KEY or .env.local and has the required access. Stop the fixture backend first. Start the live backend with uv run --project backend --locked python backend/src/mini_codex_backend/server.py. Before using Tauri, confirm that /api/health reports agents mode with no configuration error.

Allow at most two live inputs and five minutes from starting live mode. In a new Tauri conversation, send “Remember Green Star as this conversation’s nickname. Reply with one sentence containing it.” Then send “Give me only the nickname we chose.” Observe partial output before completion, Green Star in the follow-up, two distinct Turns in the same Session, and two replies without duplicates after reopening the app with the backend still running. If the result is unclear, access fails, or the limit is reached, stop without further submissions or retries.

Record the commands, observed evidence, submission and remote Turn counts, and what remains unverified in this practice folder's README. Report automated fixture, Tauri fixture, live API, and live Tauri results separately. If access or window control is unavailable, record that check as not run and explain why. Keep HTTP evidence separate from native-window evidence. Keep API keys out of prompts, output, and records.
```

**Completion criteria** · Fixture checks cover streaming, Stop, errors, reconnect, duplicate prevention, and invalid TOML. With live access, verify streaming and two distinct Turns in the same Session in Tauri, then reopen the window and confirm that the Run and replies are not duplicated. Record unavailable live checks separately from fixture results.

## Run the app from this folder

Start the keyless fixture backend in the first terminal:

```sh
python3 backend/src/mini_codex_backend/server.py --fixture --config tests/e2e/fixtures/empty.toml
```

After fixture verification, stop the fixture backend before switching to live mode. Set `OPENAI_API_KEY` or use the app folder's `.env.local`. Select your model in `~/.mini-codex/config.toml`, then run:

```sh
uv sync --project backend
uv run --project backend --locked python backend/src/mini_codex_backend/server.py
```

Check the live backend from another terminal. Before submitting in Tauri, confirm that `mode` is `agents` and the backend reports no configuration error.

```sh
curl --fail --silent --show-error http://127.0.0.1:8765/api/health
```

In the second terminal, install the frontend dependencies:

```sh
npm ci
```

For a browser check, run:

```sh
npm run dev
```

For desktop verification, prepare the platform tools for Tauri and stop a manually started Vite server with `Ctrl+C`. Run Tauri with the backend for the mode you want to verify:

```sh
npm run tauri -- dev
```

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can verify fixtures. Send `/markdown-slow` and reload the browser once partial output appears. In Tauri, reopen the window with the backend still running to check reconnection. The same Run should have one reply. Send `/markdown-stop` and check that Stop preserves the partial reply.

### Live API verification in Tauri

Use a new conversation after switching to live mode. Send the two Green Star prompts from the lesson in order and stop within two inputs and five minutes. Inspect `GET /api/conversations/<conversation-id>` and confirm that the two Runs share a `session_id` and have distinct `turn_id` values. Reopen Tauri with the backend still running and check for duplicate replies. Record the observed IDs, submission counts, and any unverified items.

Close the app and stop both terminal processes before moving on.

## Automated checks

```sh
npm test
npm run build
```

Stop any manually started servers before running Playwright. Install Chromium on first use or after a Playwright upgrade.

```sh
npx playwright install chromium
npx playwright test --config playwright.config.ts
npx playwright test --config playwright.lifecycle.config.ts
```
