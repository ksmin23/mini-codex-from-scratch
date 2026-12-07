import {test,expect, type Page} from '@playwright/test';
import {join} from 'node:path';
import {labels,openChat} from './helpers';
const API='http://127.0.0.1:8765/api';
async function setup(page:Page,name:string){
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
 const p=await(await page.request.post(API+'/projects',{data:{name,folder:root}})).json();const rev=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
 const snap=await(await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:rev.id,paths:['app.py'],request_id:crypto.randomUUID()}})).json();
 const c=await(await page.request.post(API+'/conversations',{data:{project_id:p.id}})).json();await page.request.post(API+'/selection',{data:{project_id:p.id,conversation_id:c.id}});await page.reload();return {p,c,snap};
}
test('Unified settings: one entry, scoped controls, focus and no API writes',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);await expect(page.getByRole('button',{name:t.executionOptions})).toBeEnabled();
 let writes=0;page.on('request',r=>{if(r.url().includes('/api/')&&r.method()==='POST')writes++;});
 const trigger=page.getByRole('button',{name:t.approvalExplain});await expect(trigger).toContainText(t.unifiedNotApplicable);await expect(page.locator('.composer .local-mode')).toHaveCount(0);
 await trigger.focus();await page.keyboard.press('Enter');const menu=page.getByRole('dialog',{name:t.approvalMenu,exact:true});
 await expect(menu.getByRole('radio')).toHaveCount(2);await expect(menu.getByRole('radio').first()).toBeDisabled();await expect(menu.getByRole('checkbox',{name:t.localEnable,exact:true})).toBeDisabled();
 await expect(menu).toContainText(t.unifiedNeedSnapshot);await expect(menu).toContainText(t.unifiedLocalOff);await expect(menu).toContainText(t.approvalLimits);await expect(menu).not.toContainText('Learn more');
 await expect(menu.getByRole('button',{name:t.close,exact:true})).toBeFocused();await page.keyboard.press('Escape');await expect(trigger).toBeFocused();
 await page.keyboard.press('Space');await page.keyboard.press('Tab');await expect(page.getByRole('button',{name:t.executionOptions})).toBeFocused();
 await trigger.click();await page.keyboard.press('Shift+Tab');await expect(page.locator('textarea')).toBeFocused();await page.locator('textarea').fill('retained draft');await trigger.click();await page.locator('.sidebar h1').click();await expect(trigger).toHaveAttribute('aria-expanded','false');await expect(page.locator('textarea')).toHaveValue('retained draft');
 await page.getByRole('button',{name:t.executionOptions}).click();await expect(page.locator('.options-popover')).not.toContainText(t.approvalAuto);await page.keyboard.press('Escape');
 const a=await trigger.boundingBox(),m=await page.locator('.model-actions').boundingBox();expect(a&&m).toBeTruthy();if(page.viewportSize()!.width===640)expect(m!.y).toBeGreaterThanOrEqual(a!.y+a!.height);else expect(a!.x).toBeLessThan(m!.x);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);expect(writes).toBe(0);
});
test('Unified settings: local opt-in, mutual exclusion and stored hosted policy',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {c}=await setup(page,'Unified '+info.project.name);
 await page.locator('textarea').fill('Keep this draft');await page.getByRole('checkbox',{name:t.useSnapshot,exact:false}).check();
 const trigger=page.getByRole('button',{name:t.approvalExplain});await trigger.click();const menu=page.getByRole('dialog',{name:t.approvalMenu,exact:true});
 let writes=0;page.on('request',r=>{if(r.url().includes('/api/')&&r.method()==='POST')writes++;});
 const local=menu.getByRole('checkbox',{name:t.localEnable,exact:true});await local.check();await expect(trigger).toContainText(t.unifiedLocalPolicy);await expect(page.getByRole('checkbox',{name:t.codingExercise,exact:true})).not.toBeChecked();
 await expect(menu.getByRole('radio').first()).toBeDisabled();await expect(page.locator('header').getByRole('checkbox',{name:t.localEnable,exact:true})).toHaveCount(0);
 const bounds=await menu.boundingBox();expect(bounds!.x).toBeGreaterThanOrEqual(0);expect(bounds!.y).toBeGreaterThanOrEqual(0);expect(bounds!.x+bounds!.width).toBeLessThanOrEqual(page.viewportSize()!.width);
 if(info.project.use.viewport?.width===1160)await page.screenshot({path:process.env.MINI_UNIFIED_SHOTS?join(process.env.MINI_UNIFIED_SHOTS,info.project.use.locale+'-local.png'):info.outputPath('unified-local-popup.png')});
 await local.uncheck();await expect(trigger).toContainText(t.unifiedNotApplicable);await expect(menu).toContainText(t.unifiedToolOff);await page.keyboard.press('Escape');
 await page.getByRole('checkbox',{name:t.codingExercise,exact:true}).check();await trigger.click();await expect(local).not.toBeChecked();const none=menu.getByRole('radio',{name:new RegExp(t.approvalNone)});await expect(none).toBeEnabled();
 await page.keyboard.press('ArrowDown');await expect(none).toBeFocused();await expect(none).toHaveAttribute('aria-checked','true');await expect(trigger).toContainText(t.approvalNone);
 const automatic=menu.getByRole('radio',{name:new RegExp(t.approvalAuto)});await page.keyboard.press('ArrowRight');await expect(automatic).toHaveAttribute('aria-checked','true');await page.keyboard.press('ArrowLeft');await expect(none).toHaveAttribute('aria-checked','true');await page.keyboard.press('Home');await expect(automatic).toHaveAttribute('aria-checked','true');await page.keyboard.press('End');await expect(none).toHaveAttribute('aria-checked','true');await expect(none).toBeFocused();await expect(page.locator('textarea')).toHaveValue('Keep this draft');
 if(info.project.use.viewport?.width===1160)await page.screenshot({path:process.env.MINI_UNIFIED_SHOTS?join(process.env.MINI_UNIFIED_SHOTS,info.project.use.locale+'-hosted.png'):info.outputPath('unified-hosted-popup.png')});
 await page.keyboard.press('Tab');await expect(menu).toHaveCount(0);await expect(page.getByRole('button',{name:t.executionOptions})).toBeFocused();expect(writes).toBe(0);await page.reload();await expect(trigger).toContainText(t.unifiedNotApplicable);await trigger.click();await expect(none).toHaveAttribute('aria-checked','true');await expect(none).toBeDisabled();await page.keyboard.press('Escape');
 expect((await(await page.request.get(API+'/conversations/'+c.id)).json()).runs).toHaveLength(0);
});
test('APUX-02/05: uncertain submission pins coding scope across reload and explicit retry',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {c}=await setup(page,'Pinned '+info.project.name);
 await page.getByRole('checkbox',{name:t.useSnapshot,exact:false}).check();await page.getByRole('checkbox',{name:t.codingExercise,exact:true}).check();await expect(page.getByRole('button',{name:t.approvalExplain})).toContainText(t.approvalAuto);
 const payloads:any[]=[];await page.route('**/api/conversations/*/runs',async route=>{payloads.push(route.request().postDataJSON());await route.abort('failed');});
 await page.locator('textarea').fill('Pinned code request');await page.getByRole('button',{name:t.send,exact:true}).click();await expect(page.getByRole('button',{name:t.approvalExplain})).toContainText(t.approvalPinned);await page.reload();
 await expect(page.getByRole('button',{name:t.approvalExplain})).toContainText(t.approvalPinned);await page.getByRole('checkbox',{name:t.codingExercise,exact:true}).uncheck();
 await page.getByRole('button',{name:t.send,exact:true}).click();await expect.poll(()=>payloads.length).toBe(2);expect(payloads[1]).toEqual(payloads[0]);expect(payloads[1].coding_task).toBe(true);
 expect((await(await page.request.get(API+'/conversations/'+c.id)).json()).runs).toHaveLength(0);
});
test('APUX-03/04/06/07: synthetic states distinguish policy, lookup and test outcome',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {c,snap}=await setup(page,'States '+info.project.name);
 await page.request.post(API+'/conversations/'+c.id+'/runs',{data:{prompt:'synthetic state UI',request_id:crypto.randomUUID(),snapshot_id:snap.id,coding_task:true}});
 await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+c.id)).json()).runs[0].status).toBe('completed');
 const saved=await(await page.request.get(API+'/conversations/'+c.id)).json();let mode='failed';let rechecks=0;
 await page.route('**/api/conversations/'+c.id+'/events',route=>route.abort());
 await page.route('**/api/conversations/'+c.id,route=>{const data=structuredClone(saved),r=data.runs[0];r.submission_state=mode==='failed'?'prepared':'submitted';r.approval_state=mode;r.approval_reason=mode==='failed'?'approvalRejected':null;r.approval_confirmed=mode==='confirmed'?'auto_review':null;r.approval_check=mode==='confirmed'?{state:'unknown',reason:'approvalLookupFailed',checked_at:'synthetic',review:null}:null;return route.fulfill({json:data});});
 await page.route('**/api/runs/*/approval/recheck',route=>{rechecks++;return route.fulfill({json:saved.runs[0]});});
 await page.reload();const card=page.getByRole('region',{name:t.codingResult});await expect(card).toContainText(t.approvalState_failed);await expect(card).toContainText(t.approvalInputNotSent);await expect(card).toContainText(t.approvalRejected);
 mode='confirmed';await page.reload();await expect(card).toContainText(t.approvalState_confirmed);await expect(card).toContainText(t.approvalLookupFailed);await expect(card).not.toContainText('auto_review → auto_review');await page.getByRole('button',{name:t.approvalRecheck,exact:true}).click();expect(rechecks).toBe(1);
 await page.getByText(t.runOptions,{exact:true}).click();await expect(page.locator('.run-options')).toContainText('auto_review');await expect(page.locator('.run-options')).toContainText(t.approvalDecisionUnobserved);
});

test('Two hosted modes: saved value, input loss and explicit retry remain pinned',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {c}=await setup(page,'Review modes '+info.project.name);
 const snapshot=page.getByRole('checkbox',{name:t.useSnapshot,exact:false}),coding=page.getByRole('checkbox',{name:t.codingExercise,exact:true});
 await snapshot.check();await coding.check();const trigger=page.getByRole('button',{name:t.approvalExplain});await trigger.click();await page.getByRole('radio',{name:new RegExp(t.approvalNone)}).click();await expect(trigger).toContainText(t.approvalNone);await page.keyboard.press('Escape');
 await page.reload();await expect(trigger).toContainText(t.unifiedNotApplicable);await snapshot.check();await coding.check();await expect(trigger).toContainText(t.approvalNone);
 const sent:any[]=[];await page.route('**/api/conversations/*/runs',async route=>{sent.push(route.request().postDataJSON());await route.abort('failed');});
 await page.locator('textarea').fill('mode pinned');await trigger.click();await expect(page.getByRole('dialog',{name:t.approvalMenu,exact:true})).toBeVisible();await page.locator('form').evaluate(form=>(form as HTMLFormElement).requestSubmit());await expect(trigger).toBeDisabled();await expect(page.getByRole('dialog',{name:t.approvalMenu,exact:true})).toHaveCount(0);await page.reload();await expect(trigger).toContainText(t.approvalNone);await expect(trigger).toBeDisabled();await page.getByRole('button',{name:t.send,exact:true}).click();await expect.poll(()=>sent.length).toBe(2);expect(sent[0].review).toBe('none');expect(sent[1]).toEqual(sent[0]);expect((await(await page.request.get(API+'/conversations/'+c.id)).json()).runs).toHaveLength(0);
});
