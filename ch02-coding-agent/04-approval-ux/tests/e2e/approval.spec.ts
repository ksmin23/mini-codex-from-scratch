import {test,expect, type Page} from '@playwright/test';
import {labels,openChat} from './helpers';
const API='http://127.0.0.1:8765/api';
async function setup(page:Page,name:string){
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
 const p=await(await page.request.post(API+'/projects',{data:{name,folder:root}})).json();const rev=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
 const snap=await(await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:rev.id,paths:['app.py'],request_id:crypto.randomUUID()}})).json();
 const c=await(await page.request.post(API+'/conversations',{data:{project_id:p.id}})).json();await page.request.post(API+'/selection',{data:{project_id:p.id,conversation_id:c.id}});await page.reload();return {p,c,snap};
}
test('APUX-01/02: separate explanation, keyboard focus and responsive layout without writes',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);await expect(page.getByRole('button',{name:t.executionOptions})).toBeEnabled();
 let writes=0;page.on('request',r=>{if(r.url().includes('/api/')&&r.method()==='POST')writes++;});
 const trigger=page.getByRole('button',{name:t.approvalExplain});await expect(trigger).toContainText(t.approvalCodingOnly);await trigger.focus();await page.keyboard.press('Enter');
 await expect(trigger).toHaveAttribute('aria-expanded','true');const menu=page.getByRole('menu',{name:t.approvalMenu,exact:true});await expect(menu.getByRole('menuitemradio')).toHaveCount(2);await expect(menu).toContainText(t.approvalLimits);await expect(menu).not.toContainText('Learn more');
 await page.keyboard.press('ArrowDown');await expect(menu.getByRole('menuitemradio',{name:new RegExp(t.approvalNone)})).toBeFocused();await page.keyboard.press('Home');await page.keyboard.press('Escape');await expect(trigger).toBeFocused();await page.keyboard.press('Space');await page.keyboard.press('Tab');await expect(page.getByRole('button',{name:t.executionOptions})).toBeFocused();
 await trigger.click();await page.keyboard.press('Shift+Tab');await expect(page.locator('textarea')).toBeFocused();await page.locator('textarea').fill('retained draft');await trigger.click();await page.locator('.sidebar h1').click();await expect(trigger).toHaveAttribute('aria-expanded','false');await expect(page.locator('textarea')).toHaveValue('retained draft');
 await page.getByRole('button',{name:t.executionOptions}).click();await expect(page.locator('.options-popover')).not.toContainText(t.approvalAuto);await page.keyboard.press('Escape');
 const a=await trigger.boundingBox(),m=await page.locator('.model-actions').boundingBox();expect(a&&m).toBeTruthy();if(page.viewportSize()!.width===640)expect(m!.y).toBeGreaterThanOrEqual(a!.y+a!.height);else expect(a!.x).toBeLessThan(m!.x);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);expect(writes).toBe(0);
});
test('APUX-02/05: uncertain submission pins coding scope across reload and explicit retry',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {c}=await setup(page,'Pinned '+info.project.name);
 await page.getByRole('checkbox',{name:t.useSnapshot,exact:false}).check();await page.getByRole('checkbox',{name:t.codingExercise,exact:true}).check();await expect(page.getByRole('button',{name:t.approvalExplain})).toContainText(t.approvalPlanned);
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

test('Two modes: selected menu value survives reload, input loss, and an explicit retry',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {c}=await setup(page,'Review modes '+info.project.name);
 const trigger=page.getByRole('button',{name:t.approvalExplain});await trigger.click();await page.getByRole('menuitemradio',{name:new RegExp(t.approvalNone)}).click();await expect(trigger).toContainText(t.approvalNone);await page.reload();await expect(trigger).toContainText(t.approvalNone);
 await page.getByRole('checkbox',{name:t.useSnapshot,exact:false}).check();await page.getByRole('checkbox',{name:t.codingExercise,exact:true}).check();
 const sent:any[]=[];await page.route('**/api/conversations/*/runs',async route=>{sent.push(route.request().postDataJSON());await route.abort('failed');});
 await page.locator('textarea').fill('mode pinned');await trigger.click();await expect(page.getByRole('menu',{name:t.approvalMenu,exact:true})).toBeVisible();await page.locator('form').evaluate(form=>(form as HTMLFormElement).requestSubmit());await expect(trigger).toBeDisabled();await expect(page.getByRole('menu',{name:t.approvalMenu,exact:true})).toHaveCount(0);await page.reload();await expect(trigger).toContainText(t.approvalNone);await expect(trigger).toBeDisabled();await page.getByRole('button',{name:t.send,exact:true}).click();await expect.poll(()=>sent.length).toBe(2);expect(sent[0].review).toBe('none');expect(sent[1]).toEqual(sent[0]);expect((await(await page.request.get(API+'/conversations/'+c.id)).json()).runs).toHaveLength(0);
});
