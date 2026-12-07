import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { expectRenderedAnswer, fixedLayout, labels, openChat, send } from './helpers';

test('BASE-01/02/03: send, render, switch language, persist language and reset', async ({ page }, info) => {
  const locale = info.project.use.locale!;
  const t = labels(locale);
  await openChat(page, locale);
  await expect(page.getByRole('button', { name: t.send, exact: true })).toBeDisabled();
  await page.locator('textarea').fill('   ');
  await expect(page.getByRole('button', { name: t.send, exact: true })).toBeDisabled();
  await send(page, '**사용자 원문**', locale);
  await expect(page.locator('article')).toHaveCount(1);
  await expect(page.locator('.answer table')).toHaveCount(1);
  await expect(page.locator('article').last().getByRole('status')).toContainText(labels(locale).completed);
  await expect(page.locator('textarea')).toBeEnabled();
  await expect(page.locator('.user-message')).toHaveText('**사용자 원문**');
  await expect(page.locator('.user-message strong')).toHaveCount(0);
  await expect(page.locator('.answer h1')).toHaveText('Mini-Codex Markdown');
  await expectRenderedAnswer(page.locator('.answer'), readFileSync('examples/markdown/answer.md', 'utf8'), locale);
  await expect(page.locator('.answer img, .answer script, .answer iframe')).toHaveCount(0);
  const rendered = await page.locator('.answer').innerHTML();
  const other = locale.startsWith('ko') ? 'en' : 'ko';
  await page.getByRole('combobox', { name: /^(언어|Language)$/ }).selectOption(other);
  await expect(page.getByRole('button', { name: labels(other).send, exact: true })).toBeVisible();
  expect(await page.locator('.answer').innerHTML()).toBe(rendered);
  await page.reload();
  await expect(page.getByRole('combobox', { name: /^(언어|Language)$/ })).toHaveValue(other);
  // The stages intentionally have different reload contracts.
  await expect(page.locator('article')).toHaveCount(info.config.metadata.stage === 'baseline' ? 0 : 1);
  await page.getByRole('button', { name: labels(other).newChat, exact: true }).click();
  await expect(page.locator('article')).toHaveCount(0);
  await expect(page.locator('textarea')).toHaveValue('');
});

test('BASE-04: long answer scroll keeps sidebar/header/composer fixed', async ({ page }, info) => {
  const locale = info.project.use.locale!;
  await openChat(page, locale);
  await send(page, 'Markdown 렌더링 예제를 보여줘.', locale);
  await expect(page.locator('.answer table')).toHaveCount(1);
  await expect(page.locator('article').last().getByRole('status')).toContainText(labels(locale).completed);
  await expect(page.locator('textarea')).toBeEnabled();
  await fixedLayout(page);
});

test('BASE-06/07: safe external link, no image requests, code and table internal scrolling', async ({ page, context }, info) => {
  const locale = info.project.use.locale!;
  const images: string[] = [];
  page.on('request', r => { if (r.resourceType() === 'image') images.push(r.url()); });
  // Only the external destination is stubbed: app and fixture API remain real.
  await context.route('https://openai.com/**', route => route.fulfill({ contentType: 'text/html', body: '<title>External link test</title>' }));
  await openChat(page, locale);
  await send(page, 'Markdown 표시 정책', locale);
  await expect(page.locator('article').last().getByRole('status')).toContainText(labels(locale).completed);
  await expect(page.locator('textarea')).toBeEnabled();
  await expect(page.locator('.answer table')).toHaveCount(1);
  expect(images).toEqual([]);
  await expect(page.locator('.answer img, .answer script, .answer iframe')).toHaveCount(0);
  await expect(page.locator('.answer a')).toHaveCount(2);
  const code = page.locator('.answer pre');
  expect(await code.textContent()).toContain('\n    return "Hello, "');
  for (const block of [code, page.locator('.table-scroll')]) {
    await expect(block).toHaveCSS('overflow-x', 'auto');
    expect(await block.evaluate(el => el.scrollWidth > el.clientWidth)).toBe(true);
    await block.evaluate(el => { el.scrollLeft = el.scrollWidth; });
    expect(await block.evaluate(el => el.scrollLeft)).toBeGreaterThan(0);
  }
  const html = await page.locator('.answer').innerHTML();
  const popup = page.waitForEvent('popup');
  await page.getByRole('link', { name: 'OpenAI', exact: true }).click();
  const external = await popup;
  await expect(external).toHaveURL('https://openai.com/');
  expect(await external.evaluate(() => window.opener === null)).toBe(true);
  await external.close();
  expect(await page.locator('.answer').innerHTML()).toBe(html);
  await expect(page.locator('article')).toHaveCount(1);
});

test('BASE-08: failed submission preserves draft and retry succeeds without a duplicate', async ({ page }, info) => {
  const locale = info.project.use.locale!;
  await openChat(page, locale);
  let failed = false;
  await page.route('**/api/**', async route => {
    const r = route.request();
    if (!failed && r.method() === 'POST' && /\/(chat|runs)$/.test(r.url())) {
      failed = true;
      await route.abort('failed');
    } else await route.continue();
  });
  await send(page, '실패 후 유지할 입력', locale);
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.locator('textarea')).toBeEnabled();
  await expect(page.locator('textarea')).toHaveValue('실패 후 유지할 입력');
  await send(page, '실패 후 유지할 입력', locale);
  await expect(page.locator('.answer table')).toHaveCount(1);
  await expect(page.locator('article').last().getByRole('status')).toContainText(labels(locale).completed);
  await expect(page.locator('textarea')).toBeEnabled();
  await expect(page.locator('article')).toHaveCount(1);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('BASE-09: input enforces 4000 characters and can submit at the limit', async ({ page }, info) => {
  const locale = info.project.use.locale!;
  await openChat(page, locale);
  const input = page.locator('textarea');
  await expect(input).toHaveAttribute('maxlength', '4000');
  await input.fill('x'.repeat(4000));
  await input.press('End');
  await input.press('y');
  await expect(input).toHaveValue('x'.repeat(4000));
  await page.getByRole('button', { name: labels(locale).send, exact: true }).click();
  await expect(page.locator('.answer table')).toHaveCount(1);
  await expect(input).toBeEnabled();
  await expect(page.locator('.user-message')).toHaveText('x'.repeat(4000));
});
