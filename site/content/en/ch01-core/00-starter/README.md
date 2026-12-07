# Shared starter

## Starting point and preparation

- **Starting point** · The starter displays a complete fixture Markdown answer and lets you switch between Korean and English.
- **Preparation** · Install Python 3.12 or later, Node.js 22.12 or later, and npm. Keep the Markdown sample and meeting notes for later lessons.
- **Files to review** · `examples/markdown/answer.md` and `examples/meeting-notes/meeting-notes.txt`.
- **Reference screen** · [Starter screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch01-core/00-starter/screenshots/screen.png).

```text
Check that the current working folder contains the Mini-Codex shared starter and read README.md and AGENTS.md if present. Keep the example files and use the fixture command from this lesson.

Run npm test and npm run build with the lesson's fixture configuration and synthetic data. Start the fixture backend and open the actual Tauri window with npm run tauri -- dev. Compare the dark background, sidebar, fixed composer, and blue Send button with the reference screenshot. Send a sample question and check the Markdown heading, table, and code. Verify that only the conversation scrolls and that the app keeps the selected language after you reopen it.

This lesson uses Tauri fixture mode with zero live model inputs. Record live API and live Tauri checks as not applicable. Record commands, observations, and results in the README in this practice folder, with separate entries for automated fixture checks, Tauri fixture, live API, and live Tauri. If the window cannot be opened or controlled, record the reason and list any HTTP evidence separately. Keep API keys out of prompts, output, and records.
```

## Run the app from this folder

In the first terminal, start the standard-library fixture backend:

```sh
python3 backend/src/mini_codex_backend/server.py --fixture
```

In the second terminal, install the locked npm dependencies:

```sh
npm ci
```

For the browser, run:

```sh
npm run dev
```

For the desktop app, install Rust and the platform tools for Tauri. Stop the browser's Vite server with `Ctrl+C` if it is running. Keep the fixture backend open and start Tauri:

```sh
npm run tauri -- dev
```

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window should show the dark sidebar, fixed composer, and blue Send button. Send a sample question and check the Markdown heading, table, and code. Confirm that only the conversation scrolls and that the language setting survives a browser reload or desktop relaunch.

Close the window and stop the terminal processes before continuing to Lab 01 in this same folder.

## Automated checks

```sh
npm test
npm run build
```
