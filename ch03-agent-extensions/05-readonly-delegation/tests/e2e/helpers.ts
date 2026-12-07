import { expect, type Page, type Locator } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MarkdownAnswer } from '../../src/components/MarkdownAnswer';
const ko = JSON.parse(readFileSync('src/i18n/locales/ko.json', 'utf8'));
const en = JSON.parse(readFileSync('src/i18n/locales/en.json', 'utf8'));

export const labels = (locale: string) => locale.startsWith('ko') ? ko : en;
export async function openChat(page: Page, locale: string) {
  const reset = await page.request.post('http://127.0.0.1:8765/api/selection', { data: { project_id: null, conversation_id: null } });
  // Invalid-config lifecycle cases intentionally reject all data access.
  expect([200,503]).toContain(reset.status());
  await page.goto('/');
  await page.getByRole('combobox', { name: /^(언어|Language)$/ }).selectOption(locale.startsWith('ko') ? 'ko' : 'en');
}
export async function send(page: Page, prompt: string, locale: string) {
  const t = labels(locale);
  await expect(page.getByRole('textbox', { name: t.placeholder })).toBeEnabled();
  await page.getByRole('textbox', { name: t.placeholder }).fill(prompt);
  await page.getByRole('button', { name: t.send, exact: true }).click();
}
export async function fixedLayout(page: Page) {
  const sidebar = page.locator('.sidebar');
  const header = page.locator('header');
  const composer = page.locator('form');
  const language = page.getByRole('combobox', { name: /^(언어|Language)$/ });
  const elements = [sidebar, header, composer, language];
  const boxes = () => Promise.all(elements.map(el => el.boundingBox()));
  await page.locator('.messages').evaluate(el => { el.scrollTop = 0; });
  const top = await boxes();
  await page.locator('.messages').evaluate(el => { el.scrollTop = el.scrollHeight; });
  await expect.poll(() => page.locator('.messages').evaluate(el => el.scrollTop)).toBeGreaterThan(0);
  const bottom = await boxes();
  top.forEach((box, index) => {
    expect(box).not.toBeNull();
    expect(bottom[index]).toEqual(box);
  });
  await expect(language).toBeInViewport();
  await expect(page.locator('textarea')).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
}

// Compare the app's streamed/recovered state with one-shot rendering of known raw data.
// The existing renderer unit tests independently cover the Markdown policy.
export async function expectRenderedAnswer(answer: Locator, text: string, locale: string) {
  const reference = renderToStaticMarkup(createElement(MarkdownAnswer, { text, linkErrorLabel: labels(locale).linkFailed }));
  const markup = await answer.evaluate((el, html) => {
    const template = document.createElement('template');
    template.innerHTML = html;
    // Attribute order and adjacent text-node boundaries differ between React SSR and DOM.
    // Preserve all actual content, element order, and attribute values in the comparison.
    function shape(node: Node): unknown {
      node.normalize();
      if (node.nodeType === Node.TEXT_NODE) return node.textContent;
      const element = node as Element;
      return {
        tag: element.tagName,
        attributes: Array.from(element.attributes).map(a => [a.name, a.value]).sort(),
        children: Array.from(element.childNodes).filter(n => n.nodeType !== Node.COMMENT_NODE).map(shape),
      };
    }
    return { actual: shape(el.cloneNode(true)), expected: shape(template.content.firstElementChild!) };
  }, reference);
  expect(markup.actual).toEqual(markup.expected);
}

export async function createProject(page: Page, name: string, locale: string) {
  const t = labels(locale);
  await page.getByRole('button', { name: t.addProject, exact: true }).click();
  await page.getByRole('menuitem', { name: `▱ ${t.newProject}`, exact: true }).click();
  const dialog = page.getByRole('dialog', { name: t.createProject, exact: true });
  await dialog.getByRole('textbox', { name: t.projectName, exact: true }).fill(name);
  await dialog.getByRole('button', { name: t.createProject, exact: true }).click();
  await expect(dialog).toBeHidden();
}
export async function chooseProject(page: Page, name: string | null, locale: string) {
  await page.getByRole('button', { name: name ? `▱ ${name}` : labels(locale).unassigned, exact: true }).click();
}
export async function openOptions(page: Page, locale: string) {
  const t = labels(locale);
  const popup = page.getByRole('dialog', { name: t.executionOptions, exact: true });
  if (!await popup.isVisible()) await page.getByRole('button', { name: t.executionOptions, exact: true }).click();
  return popup;
}
export async function chooseOptions(page: Page, locale: string, values: { model?: string; effort?: string | null; tier?: string }) {
  const t = labels(locale); const popup = await openOptions(page, locale);
  if (values.model !== undefined) {
    await popup.getByRole('button', { name: t.model, exact: true }).click();
    const name = values.model === 'gpt-6-astra' ? 'GPT-6 Astra' : values.model === 'gpt-6.1-sol' ? 'GPT-6.1 Sol' : values.model;
    await popup.getByRole('menuitemradio').filter({ hasText: name }).click();
  }
  if ('effort' in values) {
    if (values.effort === null) await popup.getByRole('button', { name: t.modelDefault, exact: true }).click();
    else {
      const slider = popup.getByRole('slider', { name: t.reasoning });
      await slider.press('Home');
      for (let n = 0; n < ['low','medium','high','xhigh','max'].indexOf(values.effort!); n++) await slider.press('ArrowRight');
    }
  }
  if (values.tier !== undefined) await popup.getByRole('button', { name: values.tier === 'fast' ? `ϟ ${t.speedFast}` : values.tier === 'default' ? t.speedStandard : t.speedAuto, exact: true }).click();
  await page.keyboard.press('Escape');
}
