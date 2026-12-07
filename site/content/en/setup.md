# Set up your workspace

Install Git, Python 3.12 or later, uv, Node.js 22.12 or later with npm, Rust, and the [platform tools for Tauri](desktop.md). The shell commands below use macOS or Linux syntax.

```sh
git clone --branch main https://github.com/ksmin23/mini-codex-from-scratch.git
cd mini-codex-from-scratch
```

## Copy the starter once

From the repository root, copy the shared starter into a new personal folder. Choose a different path if the example folder already exists.

```sh
practice_dir="$HOME/mini-codex-practice"
mkdir "$practice_dir" &&
  cp -R ch01-core/00-starter "$practice_dir/app" &&
  cd "$practice_dir/app"
```

1. Open this personal app folder in Codex and follow the [shared starter](ch01-00-starter.md). Keep the example files and compare the UI with the reference screenshot.
2. Continue [Lab 01](ch01-01-streaming-chat.md) in the same folder. Paste the English prompt from the web guide and implement the changes there. Continue the remaining chapters in that folder. To join at a later lesson, copy its **Starting folder** once, then open the copy in Codex.
3. Use Codex to run the keyless automated checks and drive the actual Tauri window. Review the results saved in your personal README. Compare against the reference implementation after completing the lesson.

(live-agents-setup)=
## Prepare for live Agents API checks

Lab 01 adds live mode alongside fixtures. Later lessons use the same live paths with lesson-specific settings and limits. Set `OPENAI_API_KEY` in the backend environment for a project with Agents API access, or use `.env.local` in your personal app folder as the fallback. Keep the key out of prompts, frontend code, logs, test records, and Git. Choose an available model in `~/.mini-codex/config.toml`.

Start with the fixture backend and tests. Stop the fixture backend before starting the live backend because both use port `8765`. The frontend uses port `1420`. After fixture checks pass, follow the current lesson's live instructions and stop at its input or time limit. Lab 01 allows at most two inputs in five minutes. The shared starter, Coding 1, the long-work foundation Prep, and Capstone 1 are fixture-only. From Lab 02 on, use an isolated live SQLite directory and pass it with `--sqlite-home`. Reuse this live DB only for an intentional restart check. Add `--config` for lesson-specific live tools or settings. If you lack a key, access, or control of the Tauri window, record the affected check as not run and give the reason. Keep fixture, HTTP, and native-window evidence distinct.

From the personal app folder, install the locked dependencies when needed and start the live backend.

```sh
uv sync --project backend
uv run --project backend --locked python backend/src/mini_codex_backend/server.py
```

Before submitting anything, check `/api/health` for `mode: agents` and configuration errors. Stop on access errors, uncertain outcomes, or budget exhaustion. Keep the fixture-only automatic continuation option disabled in live mode.
