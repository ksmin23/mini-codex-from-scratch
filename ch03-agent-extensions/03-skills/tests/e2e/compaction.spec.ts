import { test, expect } from '@playwright/test';
import { openChat, send, labels } from './helpers';
const API='http://127.0.0.1:8765/api';

test('COMPACT-UI: raw history, configured mode and honest fixture status survive reload',async({page},info)=>{
  const locale=info.project.use.locale!;const t=labels(locale);
  await openChat(page,locale);await send(page,'/markdown-stop',locale);
  await expect(page.locator('article .answer')).not.toBeEmpty();
  await page.getByRole('button',{name:t.stopActive,exact:true}).click();
  await expect(page.locator('article').getByRole('status')).toContainText(t.cancelled);
  const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
  const before=await(await page.request.get(API+'/conversations/'+cid)).json();
  await page.locator('.run-options summary').click();
  await expect(page.locator('.run-options')).toContainText(t.compactionRequested+': '+t.compactionBackground);
  await expect(page.locator('.run-options')).toContainText(t.compactionConfirmed+': '+t.fixtureOptions);
  await expect(page.locator('.run-options')).toContainText(t.compactionOccurrence);
  await page.reload();
  await expect(page.locator('article')).toHaveCount(1);
  await expect(page.locator('.answer')).not.toBeEmpty();
  const after=await(await page.request.get(API+'/conversations/'+cid)).json();
  expect(after.runs).toEqual(before.runs);expect(after.messages).toEqual(before.messages);
  await page.locator('.run-options summary').click();
  await expect(page.locator('.run-options')).toContainText(t.compactionOccurrence);
});
