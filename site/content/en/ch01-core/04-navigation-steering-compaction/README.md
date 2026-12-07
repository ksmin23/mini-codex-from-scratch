# Prep · Navigation, Steering, and compaction settings

## Starting point and preparation

- **Starting point** · SQLite restores projects and conversations. Running work cannot yet receive additional instructions.
- **Preparation** · Use the empty TOML by default. For synchronous compaction testing, add a separate temporary TOML with [mini_codex.compaction] and async = false, and launch a fresh DB from playwright.compaction.config.ts.
- **Files to review** · `tests/e2e/fixtures/empty.toml`, `tests/e2e/ux.spec.ts`, `tests/e2e/steering.spec.ts`, `tests/e2e/compaction.spec.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch01-core/04-navigation-steering-compaction/screenshots/screen.jpg).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use the empty TOML by default. For synchronous compaction testing, add a separate temporary TOML with [mini_codex.compaction] and async = false, and launch a fresh DB from playwright.compaction.config.ts. Review `tests/e2e/fixtures/empty.toml`, `tests/e2e/ux.spec.ts`, `tests/e2e/steering.spec.ts`, `tests/e2e/compaction.spec.ts`.

Refine Projects, Recents, and the project creation dialog. Preserve the composer placement, model menu, reasoning slider, and speed controls. Send Steering to the active Turn in the same Session and distinguish receipt from observed application. Model managed compaction settings for synchronous and asynchronous modes. Show requested mode, confirmed configuration, and observed occurrence separately. In fixtures, preserve the requested mode and the unconfirmed occurrence state on reconnect.

Complete the lesson when these checks pass: Navigation works, Steering delivery is distinguishable from application, and fixtures report compaction occurrence as unconfirmed.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npx playwright test tests/e2e/ux.spec.ts tests/e2e/steering.spec.ts, npx playwright test --config playwright.compaction.config.ts tests/e2e/compaction.spec.ts. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Locate a conversation through Projects and Recents, then send an additional instruction during a Run. Check receipt and application separately. Verify that compaction settings and the unconfirmed state survive reconnect.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 2 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Ask for a four-paragraph seasonal walking plan for Seoul. While it runs, send at most one Steering instruction to shorten the winter section to one sentence. Record receipt and observed application to the same Turn separately. Read the compaction configuration without trying to trigger compaction or retrying with a long prompt.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · Navigation works, Steering delivery is distinguishable from application, and fixtures report compaction occurrence as unconfirmed.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Locate a conversation through Projects and Recents, then send an additional instruction during a Run. Check receipt and application separately. Verify that compaction settings and the unconfirmed state survive reconnect.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 2 live inputs in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Ask for a four-paragraph seasonal walking plan for Seoul. While it runs, send at most one Steering instruction to shorten the winter section to one sentence. Record receipt and observed application to the same Turn separately. Read the compaction configuration without trying to trigger compaction or retrying with a long prompt.

Close the desktop window and stop both terminals' app processes with `Ctrl+C` before switching lessons. Reuse the same DB for restart checks and use a fresh one for independent cases.

## Automated checks

Run these checks in the personal app folder. Stop manually started servers before Playwright runs and use the fixture virtual environment if the commands require it.

```sh
npm test
npm run build
```

```sh
npx playwright test tests/e2e/ux.spec.ts tests/e2e/steering.spec.ts
```

```sh
npx playwright test --config playwright.compaction.config.ts tests/e2e/compaction.spec.ts
```

This last command is for post-lesson comparison in the reference app and checks the default background-mode indication. Use the command above it for the synchronous compaction exercise.

```sh
npx playwright test tests/e2e/compaction.spec.ts
```
