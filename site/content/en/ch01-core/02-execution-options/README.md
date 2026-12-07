# Prep · Run options

## Starting point and preparation

- **Starting point** · Streaming, Stop, and reconnection work. Model, reasoning, and speed cannot yet be selected per Run.
- **Preparation** · Reuse the empty TOML and test environment from Lab 01. Define supported values and defaults per model.
- **Files to review** · `tests/e2e/fixtures/empty.toml`, `tests/e2e/options.spec.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch01-core/02-execution-options/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Reuse the empty TOML and test environment from Lab 01. Define supported values and defaults per model. Review `tests/e2e/fixtures/empty.toml`, `tests/e2e/options.spec.ts`.

Add one model/reasoning/speed summary button inside the composer, left of Send. Open the popover upward. Include a model submenu, a keyboard-accessible reasoning slider and model-default control, and supported speed buttons. Keep the dark theme, blue selection highlight, and scroll boundary. Close on outside click. Escape closes the model submenu first and restores its focus, then closes the popover and restores focus to its trigger. Share the supported combinations across UI and backend validation. Reset to supported defaults when changing models. Persist valid selections on each new Run, restore them on reconnect, and send only valid combinations to the actual backend.

Complete the lesson when these checks pass: The popover and Send are inside the composer. The selected combination is frozen on a new Run and unsupported combinations are rejected.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npx playwright test tests/e2e/options.spec.ts. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Choose a supported combination and submit. Reconnect and compare the Run with the selections. Submit an invalid combination directly to the fixture backend to verify rejection.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Choose one supported combination and ask for a one-sentence greeting. Compare the applied request values with the Run. Use fixtures to verify unsupported combinations.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · The popover and Send are inside the composer. The selected combination is frozen on a new Run and unsupported combinations are rejected.

## Run the app from this folder

Open two terminals in the personal app folder. In the first, start the fixture backend. Stop any previously running app servers first.

```sh
python3 backend/src/mini_codex_backend/server.py --fixture --config tests/e2e/fixtures/empty.toml
```

In the second terminal, install dependencies with `npm ci`. Keep the fixture backend running while you choose one frontend. For the browser:

```sh
npm run dev
```

For the desktop app, prepare the Rust and Tauri build tools. Stop the browser Vite server first if it is running. The command starts Vite and the native Mini-Codex window:

```sh
npm run tauri -- dev
```

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Choose a supported combination and submit. Reconnect and compare the Run with the selections. Submit an invalid combination directly to the fixture backend to verify rejection.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Choose one supported combination and ask for a one-sentence greeting. Compare the applied request values with the Run. Use fixtures to verify unsupported combinations.

Close the desktop window and stop both terminals' app processes with `Ctrl+C` before switching lessons. Reuse the same DB for restart checks and use a fresh one for independent cases.

## Automated checks

Run these checks in the personal app folder. Stop manually started servers before Playwright runs and use the fixture virtual environment if the commands require it.

```sh
npm test
npm run build
```

```sh
npx playwright test tests/e2e/options.spec.ts
```
