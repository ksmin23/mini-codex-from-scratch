# Lab 03 · Document artifacts

## Starting point and preparation

- **Starting point** · Persisted conversations and Steering work. Meeting-note attachments and document cards are absent.
- **Preparation** · Use the meeting notes carried forward from the starter. Add a document fixture and checks for team-email.md.
- **Files to review** · `examples/meeting-notes/meeting-notes.txt`, `tests/e2e/documents.spec.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch01-core/05-document-artifacts/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use the meeting notes carried forward from the starter. Add a document fixture and checks for team-email.md. Review `examples/meeting-notes/meeting-notes.txt`, `tests/e2e/documents.spec.ts`.

Accept the sample meeting notes and supported text attachments. Attach a document artifact to its originating Run. Show team-email.md with preview and download, and recover a single card after reconnect. In live mode, attach the synthetic notes to hosted execution and retrieve the generated document on the same Run.

Complete the lesson when these checks pass: The preview and downloaded contents match, and one artifact card remains attached to the same Run after reconnect.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:e2e. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Send the sample meeting notes, preview and download team-email.md, then reload or reopen the desktop window with the backend running. Verify that the Run still has one result card.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Ask once for a team email draft named team-email.md based on the bundled meeting notes. Compare the remote document preview and download in Tauri and check for one card after reconnect.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · The preview and downloaded contents match, and one artifact card remains attached to the same Run after reconnect.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Send the sample meeting notes, preview and download team-email.md, then reload or reopen the desktop window with the backend running. Verify that the Run still has one result card.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Ask once for a team email draft named team-email.md based on the bundled meeting notes. Compare the remote document preview and download in Tauri and check for one card after reconnect.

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
