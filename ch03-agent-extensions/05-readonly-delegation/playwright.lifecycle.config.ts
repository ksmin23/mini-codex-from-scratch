import { defineConfig } from '@playwright/test';
import common from './playwright.config';

// Lifecycle tests own and restart their backend. Never run alongside the regular suite.
export default defineConfig({
  ...common,
  testDir: './tests/lifecycle',
  reporter: [['list'], ['json', { outputFile: 'test-results/lifecycle-results.json' }]],
  webServer: [{ command: 'npm run dev', url: 'http://127.0.0.1:1420', reuseExistingServer: false }],
});
