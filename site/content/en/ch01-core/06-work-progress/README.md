# Lab 04 · Work progress and CSV results

## Starting point and preparation

- **Starting point** · Document preview and download work. CSV summaries and work progress are absent.
- **Preparation** · Use the synthetic sales CSV and expected monthly totals. Test completion and Stop on separate Runs.
- **Files to review** · `examples/sales/sales.csv`, `examples/sales/monthly-summary.csv`, `tests/e2e/progress.spec.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch01-core/06-work-progress/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Use the synthetic sales CSV and expected monthly totals. Test completion and Stop on separate Runs. Review `examples/sales/sales.csv`, `examples/sales/monthly-summary.csv`, `tests/e2e/progress.spec.ts`.

Show observable progress in an expandable timeline. Render monthly-summary.csv as a table and download the original artifact bytes. Keep work events already observed on cancellation. In live mode, drive the timeline from exposed stream and history events and retrieve the hosted CSV. Keep deterministic aggregation in the fixture.

Complete the lesson when these checks pass: The completed CSV matches the reference totals. A stopped Run retains its work history and publishes no result artifact.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:e2e. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. Attach the sample sales CSV. Check the work history, preview and download monthly-summary.csv, then cancel a separate fixture Run and check its retained history.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Ask once for a monthly aggregation of the bundled synthetic sales CSV as monthly-summary.csv. Verify Tauri's work history and retrieved file. Exercise Stop separately in fixtures.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · The completed CSV matches the reference totals. A stopped Run retains its work history and publishes no result artifact.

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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. Attach the sample sales CSV. Check the work history, preview and download monthly-summary.csv, then cancel a separate fixture Run and check its retained history.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Ask once for a monthly aggregation of the bundled synthetic sales CSV as monthly-summary.csv. Verify Tauri's work history and retrieved file. Exercise Stop separately in fixtures.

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
