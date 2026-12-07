import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { expectRenderedAnswer, fixedLayout, labels, openChat, send } from './helpers';

const source = readFileSync('examples/markdown/answer.md', 'utf8');
const API = 'http://127.0.0.1:8765/api';
async function getRun(page: Page, id: string) {
  const response = await page.request.get(`${API}/runs/${id}`);
  expect(response.status()).toBe(200);
  return response.json();
}
async function submit(page: Page, prompt: string, locale: string) {
  const response = page.waitForResponse(r => r.request().method() === 'POST' &&
    /\/api\/conversations\/[^/]+\/runs$/.test(r.url()));
  await send(page, prompt, locale);
  const submitted = await response;
  expect(submitted.status()).toBe(202);
  return submitted.json();
}
const article = (page: Page, id: string) => page.locator(`article[data-run-id="${id}"]`);
const cid = (page: Page) => page.evaluate(() => localStorage.getItem('mini-codex-conversation'));

test('LAB01-01: partial stream → reload while running → complete → reload without duplicate', async ({ page }, info) => {
  const locale = info.project.use.locale!;
  const t = labels(locale);
  await openChat(page, locale);
  const run = await submit(page, '/markdown-slow', locale);
  const conversation = await cid(page);
  expect(conversation).toBeTruthy();
  const row = article(page, run.id);
  await expect(row.getByRole('status')).toContainText(t.running);
  await expect.poll(() => row.locator('.answer').innerText()).not.toBe('');
  const partial = await getRun(page, run.id);
  expect(partial.status).toBe('running');
  expect(partial.text.length).toBeGreaterThan(0);
  expect(partial.text.length).toBeLessThan(source.length);
  await expect(page.locator('textarea')).toBeEnabled();
  await expect(page.getByRole('button', { name: t.steerSend, exact: true })).toBeDisabled();
  const other = locale.startsWith('ko') ? 'en' : 'ko';
  await page.getByRole('combobox', { name: /^(언어|Language)$/ }).selectOption(other);
  await expect(row.getByRole('status')).toContainText(labels(other).running);
  await expect(page.getByRole('button', { name: labels(other).stop, exact: true })).toBeEnabled();
  await page.getByRole('combobox', { name: /^(언어|Language)$/ }).selectOption(locale.startsWith('ko') ? 'ko' : 'en');
  await page.reload();
  await expect(row).toHaveCount(1);
  expect(await cid(page)).toBe(conversation);
  await expect.poll(async () => (await getRun(page, run.id)).status).toBe('completed');
  await expect(row.getByRole('status')).toContainText(t.completed);
  const complete = await getRun(page, run.id);
  expect(complete.text).toBe(source);
  expect(complete.text.startsWith(partial.text)).toBe(true);
  await expect(row.locator('.answer table')).toHaveCount(1);
  await expectRenderedAnswer(row.locator('.answer'), complete.text, locale);
  const cancelCompleted = await page.request.post(`${API}/runs/${run.id}/cancel`, { data: {} });
  expect((await cancelCompleted.json()).status).toBe('completed');
  const html = await row.locator('.answer').innerHTML();
  await expect(page.locator('textarea')).toBeEnabled();
  let lookupFailed = false;
  await page.route(`**/api/conversations/${conversation}`, route => {
    if (!lookupFailed) { lookupFailed = true; return route.abort('failed'); }
    return route.continue();
  });
  await page.reload();
  await expect(page.getByRole('alert')).toHaveText(t.connectionFailed);
  await page.getByRole('button', { name: t.retry, exact: true }).click();
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(row.getByRole('status')).toContainText(t.completed);
  expect(await row.locator('.answer').innerHTML()).toBe(html);
  await expect(page.locator('article')).toHaveCount(1);
  await fixedLayout(page);
});

test('LAB01-02: cancel open fence → reload preserves partial → follow-up uses a distinct Run', async ({ page }, info) => {
  const locale = info.project.use.locale!;
  const t = labels(locale);
  await openChat(page, locale);
  const run = await submit(page, '/markdown-stop', locale);
  const conversation = await cid(page);
  const row = article(page, run.id);
  await expect(row.locator('pre code')).toContainText('    return "');
  const partial = await getRun(page, run.id);
  expect(partial.status).toBe('running');
  expect(partial.text).toBe(source.slice(0, source.indexOf('    return') + 12));
  await row.getByRole('button', { name: t.stop, exact: true }).click();
  await expect.poll(async () => (await getRun(page, run.id)).status).toBe('cancelled');
  await expect(row.getByRole('status')).toContainText(t.cancelled);
  expect((await getRun(page, run.id)).text).toBe(partial.text);
  await expectRenderedAnswer(row.locator('.answer'), partial.text, locale);
  const html = await row.locator('.answer').innerHTML();
  await page.reload();
  await expect(row.getByRole('status')).toContainText(t.cancelled);
  expect(await row.locator('.answer').innerHTML()).toBe(html);
  expect(await cid(page)).toBe(conversation);
  await expect(page.locator('article')).toHaveCount(1);
  await expect(page.locator('textarea')).toBeEnabled();
  const next = await submit(page, '후속 질문', locale);
  expect(next.id).not.toBe(run.id);
  expect(await cid(page)).toBe(conversation);
  await expect(article(page, next.id).getByRole('status')).toContainText(t.completed);
  expect((await getRun(page, next.id)).text).toBe(source);
  await expect(row).toHaveCount(1);
  await expect(page.locator('article')).toHaveCount(2);
  await fixedLayout(page);
});

test('LAB01-03: partial failure is visible and the next request succeeds', async ({ page }, info) => {
  const locale = info.project.use.locale!;
  const t = labels(locale);
  await openChat(page, locale);
  const run = await submit(page, '/fixture-error', locale);
  const row = article(page, run.id);
  await expect(row.getByRole('status')).toContainText(t.failed);
  await expect(row.getByRole('alert')).toBeVisible();
  const failure = await getRun(page, run.id);
  expect(failure.status).toBe('failed');
  expect(failure.text.length).toBeGreaterThan(0);
  await expect(page.locator('textarea')).toBeEnabled();
  const next = await submit(page, '다시 질문', locale);
  await expect(article(page, next.id).getByRole('status')).toContainText(t.completed);
  await expect(page.locator('article')).toHaveCount(2);
  await expect(row.getByRole('status')).toContainText(t.failed);
});
