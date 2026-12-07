import { defineConfig } from '@playwright/test';
import { existsSync } from 'node:fs';

// A single shared harness also runs on the text-only common starting point.
const lab01 = existsSync('backend/src/mini_codex_backend/service.py');
export default defineConfig({
  testDir: './tests/e2e',
  testIgnore: ['**/foundation.spec.ts','**/mcp.spec.ts','**/local-tools.spec.ts','**/budget.spec.ts','**/workspace.spec.ts','**/snapshot-hosted.spec.ts','**/coding.spec.ts','**/approval.spec.ts','**/patch.spec.ts','**/inline-feedback.spec.ts'],
  metadata: { stage: lab01 ? 'lab01' : 'baseline' },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 30_000,
  expect: { timeout: 12_000 },
  reporter: [['list'], ['json', { outputFile: 'test-results/e2e-results.json' }]],
  use: {
    baseURL: 'http://127.0.0.1:1420',
    browserName: 'chromium',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: ['ko', 'en'].flatMap(language => [1160, 640].map(width => ({
    name: `${language}-${width}`,
    use: { locale: language, viewport: { width, height: 760 } },
  }))),
  webServer: [
    {
      command: 'python3 backend/src/mini_codex_backend/server.py --fixture' +
        (lab01 ? ' --config tests/e2e/fixtures/empty.toml' : ''),
      // The common backend has no GET health route. TCP readiness works on both stages.
      port: 8765,
      reuseExistingServer: false,
      env: { OPENAI_API_KEY: '', MINI_CODEX_SQLITE_HOME: `test-results/e2e-db-${process.pid}`, MINI_CODEX_MODEL: 'fixture-test-model', MINI_CODEX_REQUEST_TIMEOUT_SECONDS: '45' },
    },
    { command: 'npm run dev', url: 'http://127.0.0.1:1420', reuseExistingServer: false },
  ],
});
