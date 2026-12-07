# Advanced 2 · Register and use Skills

## Starting point and preparation

- **Starting point** · Read-only MCP selection works. Skill registration and Run-specific identity are missing.
- **Preparation** · Add PyYAML==6.0.3 to the fixture requirements. Prepare the documentation research Skill, example format, and config generator that uses the local Skill's absolute path.
- **Files to review** · `requirements-fixture.txt`, `examples/skills/docs-research`, `tests/e2e/fixtures/skills-config.py`, `tests/e2e/fixtures/mcp.toml`, `playwright.skills.config.ts`.
- **Reference screen** · [Lesson screenshot](https://github.com/ksmin23/mini-codex-from-scratch/blob/main/learning-resources/ch03-agent-extensions/03-skills/screenshots/screen.png).

```text
Build this lesson in the current personal working folder. Read README.md and AGENTS.md if present. Check the starting conditions and report other mismatches before editing. Use the guide's reference screenshot to compare the native UI. Keep the established theme and behavior outside this lesson, and compare the reference source after completing the work.

Prepare the lesson in this folder. Add PyYAML==6.0.3 to the fixture requirements. Prepare the documentation research Skill, example format, and config generator that uses the local Skill's absolute path. Review `requirements-fixture.txt`, `examples/skills/docs-research`, `tests/e2e/fixtures/skills-config.py`, `tests/e2e/fixtures/mcp.toml`, `playwright.skills.config.ts`.

Register and select the bundled docs research Skill and check its required read-only MCP. Freeze the Skill identifier, active version, and hash on the Run and restore them after reconnect. Expose the permitted Skill to the live hosted Run. Log evidence that its instructions were read separately from selection and configuration; label fixture evidence as fixture.

Complete the lesson when these checks pass: The dependency applies and the same Run's Skill identity and hash restore. Fixture evidence is kept separate from evidence of live hosted instruction reading.

Run the automated checks directly with the lesson's fixtures and synthetic data. Run npm test, npm run build, npm run test:types, npx playwright test --config playwright.skills.config.ts --project=ko-900 --project=en-900. Install Playwright's Chromium when needed and stop any manual test servers before running Playwright. Launch the actual Tauri window with npm run tauri -- dev and use the lesson's fixture backend. In a new empty conversation, select OpenAI Docs first, then the documentation research Skill. Ask for a documentation comparison and inspect the Run's Skill name, pinned hash, and fixture read indicator.

After automated checks and Tauri fixture checks pass, proceed only if OPENAI_API_KEY or .env.local and Agents API access are available. Stop the fixture backend first. Start the locked live backend as described in the guide and confirm agents mode with no configuration error at /api/health. Use a separate temporary live DB where required and reuse it only for recovery checks. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Stop further submissions on access errors, uncertain outcomes, or a reached limit. Keep the previous OpenAI Docs registration in the live TOML and add the bundled SKILL.md absolute path under [[skills.config]]. Select only those two entries. Ask once for the role of Sessions using the bundled Skill's format and official documentation. Record missing evidence of reading separately from verified selection and configuration.

Record commands, observed evidence, and results in the personal README. Separate automated fixture checks, the Tauri fixture window, live API, and live Tauri evidence. If the window cannot be opened or controlled, record the reason and any HTTP evidence separately. For live checks record input and observed remote Turn counts; keep API keys out of all prompts, output, and records.
```

**Completion criteria** · The dependency applies and the same Run's Skill identity and hash restore. Fixture evidence is kept separate from evidence of live hosted instruction reading.

## Run the app from this folder

Open two terminals in the personal app folder. In the first, start the fixture backend. Stop any previously running app servers first.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-fixture.txt
unset OPENAI_API_KEY
fixture_dir=$(mktemp -d)
cp -R examples/workspace/demo-api "$fixture_dir/demo-api"
python3 tests/e2e/fixtures/skills-config.py > "$fixture_dir/skills.toml"
python3 backend/src/mini_codex_backend/server.py --fixture \
  --config "$fixture_dir/skills.toml" --sqlite-home "$fixture_dir/db" \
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

[Browser app](http://127.0.0.1:1420/) or the Mini-Codex window can be used for fixture checks. In a new empty conversation, select OpenAI Docs first, then the documentation research Skill. Ask for a documentation comparison and inspect the Run's Skill name, pinned hash, and fixture read indicator.

### Live API verification in Tauri

[Prepare the live backend](setup.md#live-agents-setup) before using the Tauri window. At most 1 live input in 5 minutes from starting live mode. Count initial prompts, continuation, and Steering together. Keep the previous OpenAI Docs registration in the live TOML and add the bundled SKILL.md absolute path under [[skills.config]]. Select only those two entries. Ask once for the role of Sessions using the bundled Skill's format and official documentation. Record missing evidence of reading separately from verified selection and configuration.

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
npx playwright test --config playwright.skills.config.ts --project=ko-900 --project=en-900
```
