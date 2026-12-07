import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  testMatch: 'long-work-integration.spec.ts',
  timeout: 45000,
  workers: 1,
  use: {baseURL: 'http://127.0.0.1:1420', viewport: {width: 900, height: 700}},
  projects: ['ko', 'en'].map(locale => ({name: locale, use: {locale}})),
  webServer: {command: 'npm run dev', port: 1420, reuseExistingServer: false},
});
