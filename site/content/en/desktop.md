# Run the desktop app

The lessons finish in a native Tauri window. The browser demo on the [home page](index.md) is a separate way to try the completed app with fixtures.

## Prerequisites

Install the tools in [workspace setup](setup.md), Rust, and the tools for your operating system. On macOS, check `rustc --version`, `cargo --version`, and `xcode-select -p`. On Windows and Linux, follow the [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/).

## Run a lesson in Tauri

1. Open two terminals in the same personal app folder. In the first, run the backend command for the lesson and mode you want to check.
2. In the second, run `npm ci`. Stop any manually started Vite server with `Ctrl+C`, then start Tauri with `npm run tauri -- dev`. Tauri starts Vite and opens the Mini-Codex window.
3. Follow the lesson's verification steps and compare its reference screen. When finished, close the window and stop any remaining terminal processes with `Ctrl+C`.

## Build and verify the final desktop app

In your completed personal app folder, run `npm ci`, stop manually started browser and Tauri processes, and build the debug bundle.

```sh
npm run tauri -- build --debug -- --locked
```

Start the backend separately in the mode you want to verify, then open the built app. Reopen an existing result and check chat, snapshot, approval, artifact, and reconnect behavior with synthetic files. Keep automatic continuation disabled in live mode.
