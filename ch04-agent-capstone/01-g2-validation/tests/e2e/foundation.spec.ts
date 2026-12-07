import {test,expect} from '@playwright/test';
import {labels,openChat,send} from './helpers';
const API='http://127.0.0.1:8765/api';
for(const scenario of ['pause','cancel','deadline'])test('foundation '+scenario,async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);await openChat(page,locale);
 await send(page,'Explain the read-only source constraints.',locale);
 await expect(page.getByRole('button',{name:t.foundation_create,exact:true})).toBeVisible();
 await expect.poll(async()=>{const w=await(await page.request.get(API+'/workspace')).json();return (await(await page.request.get(API+'/conversations/'+w.selection.conversation_id)).json()).runs[0]?.status;}).toBe('completed');
 const card=page.getByRole('region',{name:t.foundationTitle,exact:true});
 const click=async(k:string)=>{await card.getByRole('button',{name:t['foundation_'+k],exact:true}).click();};
 await click('create');await click('ready');await click('start');await click('dispatch');
 if(scenario==='pause'){
  await click('pause');await expect(card.getByRole('status')).toHaveText(new RegExp(t.foundationState_paused_user));
  await click('resume');await expect(card.getByRole('alert')).toHaveText(t.foundationBlocked);
  await page.reload();await expect(card.getByRole('status')).toHaveText(new RegExp(t.foundationState_paused_user));
  await click('settle');await click('resume');await click('start');await click('summary');
  await card.locator('summary').click();await expect(card.getByRole('link',{name:new RegExp(t.foundationSource)})).toBeVisible();
  await card.getByRole('link',{name:new RegExp(t.foundationSource)}).click();await expect(page.locator('article[id^="run-"]')).toBeInViewport();
 }else if(scenario==='cancel'){
  await click('missing');await click('cancel');await expect(card.getByRole('status')).toHaveText(new RegExp(t.foundationState_stopping));
  await page.reload();await expect(card.getByRole('status')).toHaveText(new RegExp(t.foundationState_stopping));
  await click('settle');await expect(card.getByRole('status')).toHaveText(new RegExp(t.foundationState_cancelled));
  await expect(card).not.toContainText(t.foundationConflict);
 }else{
  await click('expire');await expect(card.getByRole('status')).toHaveText(new RegExp(t.foundationState_paused_budget));
  await expect(card.getByRole('alert')).toHaveText(t.foundationExpired);
 }
 const current=await(await page.request.get(API+'/workspace')).json();const cid=current.selection.conversation_id;
 const a=await(await page.request.get(API+'/conversations/'+cid+'/foundation')).json();await page.reload();await expect(card).toBeVisible();
 const b=await(await page.request.get(API+'/conversations/'+cid+'/foundation')).json();expect(b.records).toEqual(a.records);
 await card.locator('summary').click().catch(()=>{});
 await card.scrollIntoViewIfNeeded();await page.screenshot({path:`docs/screenshots/long-work-foundation/browser-${info.project.name}-${scenario}.png`});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);
 await expect(page.locator('textarea')).toBeInViewport();await expect(page.getByRole('combobox',{name:/^(언어|Language)$/})).toBeInViewport();
 await page.locator('.messages').focus();await page.keyboard.press('Home');await page.keyboard.press('Tab');
 expect(await page.evaluate(()=>document.activeElement!==document.body)).toBe(true);
});
