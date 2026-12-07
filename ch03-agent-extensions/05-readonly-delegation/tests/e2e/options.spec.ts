import { test, expect } from '@playwright/test';
import { labels, openChat, send, fixedLayout, chooseOptions, openOptions } from './helpers';
const API = 'http://127.0.0.1:8765/api';

test('OPT-02/04: options freeze at send; running changes apply only to next Run', async ({ page }, info) => {
  const locale = info.project.use.locale!; const t = labels(locale);
  await openChat(page, locale);
  await chooseOptions(page, locale, { model: 'gpt-6-astra' });
  await chooseOptions(page, locale, { effort: 'low' });
  await chooseOptions(page, locale, { tier: 'default' });
  await send(page, '/markdown-stop', locale);
  const first = page.locator('article').first();
  await expect(first.getByRole('status')).toContainText(t.running);
  await expect(first.locator('pre')).toBeVisible();
  const id = (await first.getAttribute('data-run-id'))!;
  await chooseOptions(page, locale, { model: 'gpt-6.1-sol' });
  await expect((await openOptions(page, locale)).getByRole('button', { name: t.modelDefault, exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.keyboard.press('Escape');
  await chooseOptions(page, locale, { effort: 'medium' });
  await chooseOptions(page, locale, { tier: 'fast' });
  await expect(page.getByText(t.nextRunOptions, { exact: true })).toBeVisible();
  const before = await (await page.request.get(`${API}/runs/${id}`)).json();
  expect(before.settings).toMatchObject({ model: 'gpt-6-astra', model_reasoning_effort: 'low', service_tier: 'default' });
  await first.getByRole('button', { name: t.stop, exact: true }).click();
  await expect(first.getByRole('status')).toContainText(t.cancelled);
  await send(page, '다음 실행 옵션 확인', locale);
  const next = page.locator('article').last();
  await expect(next.getByRole('status')).toContainText(t.completed);
  await next.locator('.run-options summary').click();
  await expect(next.locator('.run-options')).toContainText('gpt-6.1-sol · medium · fast');
  await expect(next.locator('.run-options')).toContainText(t.fixtureOptions);
  const nextId = (await next.getAttribute('data-run-id'))!;
  expect(nextId).not.toBe(id);
  const run = await (await page.request.get(`${API}/runs/${nextId}`)).json();
  expect(run.settings.service_tier).toBe('fast'); expect(run.confirmed_settings).toBeNull();
  await page.reload();
  await expect(page.locator('article')).toHaveCount(2);
  await fixedLayout(page);
});

test('OPT-05: pending options survive reload and retry; invalid or conflicting options are rejected', async ({ page }, info) => {
  const locale = info.project.use.locale!; const t = labels(locale);
  await openChat(page, locale);
  await chooseOptions(page, locale, { model: 'gpt-6-astra' });
  await chooseOptions(page, locale, { effort: 'high' });
  let failed = false;
  await page.route('**/runs', route => {
    if (!failed && route.request().method() === 'POST') { failed = true; return route.abort(); }
    return route.continue();
  });
  await send(page, '옵션 재시도', locale);
  await expect(page.getByRole('alert')).toBeVisible();
  const pending = await page.evaluate(() => JSON.parse(localStorage.getItem('mini-codex-pending')!));
  await page.reload();
  await expect((await openOptions(page, locale)).getByRole('slider', { name: t.reasoning })).toHaveAttribute('aria-valuetext', 'High');
  await page.keyboard.press('Escape');
  await chooseOptions(page, locale, { model: 'gpt-6.1-sol' });
  await expect(page.getByText(t.pendingOptions, { exact: true })).toBeVisible();
  await send(page, '옵션 재시도', locale);
  const row = page.locator('article');
  await expect(row.getByRole('status')).toContainText(t.completed);
  const run = await (await page.request.get(`${API}/runs/${pending.request_id}`)).json(); // request ID is deliberately distinct from Run ID
  expect(run.error).toBe('runMissing');
  const rid = (await row.getAttribute('data-run-id'))!;
  const actual = await (await page.request.get(`${API}/runs/${rid}`)).json();
  expect(actual.request_id).toBe(pending.request_id);
  expect(actual.settings.model_reasoning_effort).toBe('high');
  const endpoint = `${API}/conversations/${pending.conversation}/runs`;
  expect((await page.request.post(endpoint, { data: { prompt: pending.prompt, request_id: pending.request_id, options: { ...pending.options, service_tier: 'fast' } } })).status()).toBe(409);
  for (const options of [null, [], { model: [] }, { model_reasoning_effort: 'none' }, { model: 'bad-model' }]) {
    expect((await page.request.post(endpoint, { data: { prompt: 'invalid', request_id: crypto.randomUUID(), options } })).status()).toBe(400);
  }
  await expect(row).toHaveCount(1);
});
