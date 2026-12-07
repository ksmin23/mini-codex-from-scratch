import {defineConfig} from '@playwright/test';
import workspace from './playwright.workspace.config';

export default defineConfig({
  ...workspace,
  testMatch: '**/inline-feedback.spec.ts',
  reporter: 'list',
  projects: ['ko', 'en'].flatMap(locale => [1160, 900].map(width => ({
    name: `${locale}-${width}`,
    use: {locale, viewport: {width, height: width === 900 ? 700 : 760}},
  }))),
});
