import {test,expect} from '@playwright/test';
import {labels,openChat} from './helpers';
import {readFileSync,writeFileSync} from 'node:fs';
const API='http://127.0.0.1:8765/api';
async function setup(page:any,name:string){
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
 const p=await(await page.request.post(API+'/projects',{data:{name,folder:root}})).json();
 const rev=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
 const snap=await(await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:rev.id,paths:['app.py'],request_id:crypto.randomUUID()}})).json();
 const c=await(await page.request.post(API+'/conversations',{data:{project_id:p.id}})).json();await page.request.post(API+'/selection',{data:{project_id:p.id,conversation_id:c.id}});await page.reload();return {root,c,snap};
}
test('CODE-06/07: coding steering, durable target, separate confirmation, apply and restore',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {root,c,snap}=await setup(page,'Steer patch '+info.project.name);const before=readFileSync(root+'/app.py');
 const r=await(await page.request.post(API+'/conversations/'+c.id+'/runs',{data:{prompt:'/coding-steering',request_id:crypto.randomUUID(),snapshot_id:snap.id,coding_task:true,review:'none'}})).json();
 await page.locator('textarea').fill('Only app.py; preserve greeting(name)');await expect(page.getByRole('button',{name:t.steerSend,exact:true})).toBeEnabled();await page.getByRole('button',{name:t.steerSend,exact:true}).click();
 await expect(page.locator('.steering-message')).toContainText(t.delivery_accepted);await expect(page.getByRole('button',{name:t.patchReview,exact:true})).toBeVisible();await page.reload();
 const saved=await(await page.request.get(API+'/conversations/'+c.id)).json();expect(saved.runs).toHaveLength(1);expect(saved.messages).toHaveLength(2);expect(saved.messages[1].actual_turn_id).toBe(saved.runs[0].turn_id);expect(saved.messages[1].incorporation_state).toBe('unconfirmed');expect(readFileSync(root+'/app.py')).toEqual(before);
 await page.getByRole('button',{name:t.patchReview,exact:true}).click();const dialog=page.getByRole('dialog',{name:t.patchReview});await dialog.getByRole('button',{name:t.patchCheck,exact:true}).click();await expect(dialog).toContainText(t.patchState_reviewed);await expect(dialog).toContainText(t.patchFixture);await expect(dialog.locator('.patch-diff')).toContainText('app.py');
 await dialog.getByRole('button',{name:t.patchApply,exact:true}).click();await expect(page.getByRole('dialog',{name:t.patchConfirm})).toContainText(root);await page.getByRole('button',{name:t.cancel,exact:true}).click();expect(readFileSync(root+'/app.py')).toEqual(before);
 await page.getByRole('button',{name:t.patchApply,exact:true}).click();await page.getByRole('dialog',{name:t.patchConfirm}).getByRole('button',{name:t.patchApply,exact:true}).click();await expect(page.getByRole('dialog')).toContainText(t.patchState_applied);expect(readFileSync(root+'/app.py')).not.toEqual(before);
 await page.getByRole('button',{name:t.close,exact:true}).click();await page.reload();await page.getByRole('button',{name:t.patchReview,exact:true}).click();await expect(page.getByRole('dialog')).toContainText(t.patchState_applied);
 await page.getByRole('button',{name:t.patchRestore,exact:true}).click();await page.getByRole('dialog',{name:t.patchConfirm}).getByRole('button',{name:t.patchRestore,exact:true}).click();await expect(page.getByRole('dialog')).toContainText(t.patchState_rolled_back);expect(readFileSync(root+'/app.py')).toEqual(before);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);
});
test('CODE-07: late local conflict disables apply; no confirmation means no writes',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {root,c,snap}=await setup(page,'Conflict '+info.project.name);const before=readFileSync(root+'/app.py');
 try{
 const r=await(await page.request.post(API+'/conversations/'+c.id+'/runs',{data:{prompt:'fixture patch',request_id:crypto.randomUUID(),snapshot_id:snap.id,coding_task:true}})).json();await expect(page.getByRole('button',{name:t.patchReview,exact:true})).toBeVisible();
 expect((await page.request.post(API+'/runs/'+r.id+'/patch/apply',{data:{confirmed:false}})).status()).toBe(400);
 await page.getByRole('button',{name:t.patchReview,exact:true}).click();await page.getByRole('button',{name:t.patchCheck,exact:true}).click();await expect(page.getByRole('dialog')).toContainText(t.patchState_reviewed);
 writeFileSync(root+'/app.py','local edit\n');await page.getByRole('button',{name:t.patchApply,exact:true}).click();await page.getByRole('dialog',{name:t.patchConfirm}).getByRole('button',{name:t.patchApply,exact:true}).click();await expect(page.getByRole('dialog')).toContainText(t.patchState_conflict);await expect(page.getByRole('button',{name:t.patchApply,exact:true})).toBeDisabled();expect(readFileSync(root+'/app.py','utf8')).toBe('local edit\n');
 }finally{writeFileSync(root+'/app.py',before);}
});
test('CODE-07: delayed Stop reply cannot overwrite the completed application state',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {root,c,snap}=await setup(page,'Stop ordering '+info.project.name);const before=readFileSync(root+'/app.py');
 let releaseReview!:()=>void,releaseApply!:()=>void,releaseStop!:()=>void;
 const reviewGate=new Promise<void>(resolve=>releaseReview=resolve),applyGate=new Promise<void>(resolve=>releaseApply=resolve),stopGate=new Promise<void>(resolve=>releaseStop=resolve);
 try{
 const run=await(await page.request.post(API+'/conversations/'+c.id+'/runs',{data:{prompt:'fixture patch',request_id:crypto.randomUUID(),snapshot_id:snap.id,coding_task:true}})).json();
 await page.getByRole('button',{name:t.patchReview,exact:true}).click();await expect(page.getByRole('dialog')).toContainText(t.patchState_not_reviewed);
 await page.route('**/patch/review',async route=>{await reviewGate;await route.continue();});await page.getByRole('button',{name:t.patchCheck,exact:true}).click();
 await expect(page.getByRole('button',{name:t.patchCheck,exact:true})).toBeDisabled();await expect(page.getByRole('button',{name:t.patchStop,exact:true})).toHaveCount(0);releaseReview();await expect(page.getByRole('dialog')).toContainText(t.patchState_reviewed);
 const reviewed=await(await page.request.get(API+'/runs/'+run.id+'/patch')).json();let stopObserved=false;
 await page.route('**/patch/apply',async route=>{const response=await route.fetch();await applyGate;await route.fulfill({response});});
 await page.route('**/patch/stop',async route=>{stopObserved=true;await stopGate;await route.fulfill({json:{...reviewed,state:'applying'}});});
 await page.getByRole('button',{name:t.patchApply,exact:true}).click();await page.getByRole('dialog',{name:t.patchConfirm}).getByRole('button',{name:t.patchApply,exact:true}).click();
 await page.getByRole('button',{name:t.patchStop,exact:true}).click();await expect.poll(()=>stopObserved).toBe(true);releaseApply();await expect(page.getByRole('dialog')).toContainText(t.patchState_applied);
 const lateReply=page.waitForResponse('**/patch/stop');releaseStop();await lateReply;
 await expect(page.getByRole('dialog')).toContainText(t.patchState_applied);await expect(page.getByRole('button',{name:t.patchRestore,exact:true})).toBeVisible();await expect(page.getByRole('button',{name:t.patchStop,exact:true})).toHaveCount(0);
 await page.getByRole('button',{name:t.patchRestore,exact:true}).click();await page.getByRole('dialog',{name:t.patchConfirm}).getByRole('button',{name:t.patchRestore,exact:true}).click();await expect(page.getByRole('dialog')).toContainText(t.patchState_rolled_back);expect(readFileSync(root+'/app.py')).toEqual(before);
 }finally{releaseReview();releaseApply();releaseStop();writeFileSync(root+'/app.py',before);}
});
