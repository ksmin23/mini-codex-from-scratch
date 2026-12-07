import {test,expect}from '@playwright/test';
import {readFileSync}from 'node:fs';
import {openChat,labels,send}from './helpers';
const API='http://127.0.0.1:8765/api';
const expected=readFileSync('examples/sales/monthly-summary.csv');

test('WORK-01/02/03: CSV table, folded observations, reconnect, exact original download',async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);await openChat(page,locale);
 await page.getByRole('button',{name:t.exampleSales,exact:true}).click();await expect(page.locator('.attachment-list')).toContainText('sales.csv');
 await page.getByRole('button',{name:t.send,exact:true}).click();await expect(page.locator('.work-progress li')).toHaveCount(1);
 await expect(page.locator('.work-progress')).not.toHaveAttribute('open');await page.locator('.work-progress>summary').click();
 const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));const during=await(await page.request.get(API+'/conversations/'+cid)).json();
 await page.reload();await expect(page.locator('.artifact-card')).toHaveCount(1);const after=await(await page.request.get(API+'/conversations/'+cid)).json();
 const run=after.runs[0];expect(run.id).toBe(during.runs[0].id);expect(after.runs).toHaveLength(1);expect(run.events).toHaveLength(3);
 expect(new Set(run.events.map((e:{id:string})=>e.id)).size).toBe(3);expect(run.events.every((e:{source:string})=>e.source==='fixture')).toBe(true);
 await page.locator('.work-progress>summary').click();await expect(page.locator('.work-progress')).toContainText(t.workTimePolicy);await expect(page.locator('.work-progress')).toContainText(t.fixture);
 await page.locator('.artifact-card').click();const panel=page.locator('.artifact-panel');await expect(panel.locator('tbody tr')).toHaveCount(3);await expect(panel).toContainText('1500.75');
 const pending=page.waitForEvent('download');await panel.getByRole('button',{name:t.downloadDocument,exact:true}).click();const download=await pending;
 expect(download.suggestedFilename()).toBe('monthly-summary.csv');expect(readFileSync((await download.path())!)).toEqual(expected);
 await page.reload();await expect(panel).toContainText('1900.00');await page.keyboard.press('Escape');
 await page.getByRole('combobox',{name:/^(언어|Language)$/}).selectOption(locale.startsWith('ko')?'en':'ko');
 await page.locator('.artifact-card').click();await expect(panel).toContainText('1500.75');
});

test('WORK-04: cancel preserves incomplete tool history and accepted instruction without claiming incorporation',async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);await openChat(page,locale);await page.getByRole('button',{name:t.exampleSales,exact:true}).click();await expect(page.locator('.attachment-list')).toContainText('sales.csv');
 await send(page,'/process-slow',locale);await expect(page.locator('.work-progress li')).toHaveCount(2);await page.locator('.work-progress>summary').click();
 await page.locator('textarea').fill('월별 정렬 순서를 유지해줘.');await expect(page.getByRole('button',{name:t.steerSend,exact:true})).toBeEnabled();await page.getByRole('button',{name:t.steerSend,exact:true}).click();
 await expect(page.locator('.steering-message')).toContainText(t.delivery_accepted);await page.getByRole('button',{name:t.stopActive,exact:true}).click();
 await expect(page.locator('article').getByRole('status')).toContainText(t.cancelled);await expect(page.locator('.work-progress')).toContainText(t.workIncomplete);
 await expect(page.locator('.work-progress')).toContainText(t.workCausality);await expect(page.locator('.artifact-card')).toHaveCount(0);
 const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));const before=await(await page.request.get(API+'/conversations/'+cid)).json();await page.reload();
 const after=await(await page.request.get(API+'/conversations/'+cid)).json();expect(after.runs).toEqual(before.runs);expect(after.messages).toEqual(before.messages);
});

test('WORK-05: invalid CSV rejected and failed tool remains separate from final answer',async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);await openChat(page,locale);
 await page.locator('input[type=file]').setInputFiles({name:'bad.csv',mimeType:'text/csv',buffer:Buffer.from('date,amount\n2026-01-01,1\n')});await expect(page.getByRole('alert')).toContainText(t.invalidCsv);
 await page.getByRole('button',{name:t.exampleSales,exact:true}).click();await expect(page.locator('.attachment-list')).toContainText('sales.csv');await send(page,'/process-error',locale);
 await expect(page.locator('article').getByRole('status')).toContainText(t.failed);await page.locator('.work-progress>summary').click();await expect(page.locator('.work-progress li')).toHaveCount(2);
 const last=page.locator('.work-progress li').last();await expect(last).toContainText(t.failed);await last.locator('summary').click();await expect(last).toContainText(t.workExitCode+': 1');await expect(page.locator('.artifact-card')).toHaveCount(0);
});
