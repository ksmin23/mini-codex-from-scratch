import {test,expect} from '@playwright/test';
import {labels,openChat} from './helpers';
const API='http://127.0.0.1:8765/api';
test('CODE-03: explicit snapshot, lost HTTP response, reload, references and fixture distinction',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
 const p=await(await page.request.post(API+'/projects',{data:{name:'Hosted '+info.project.name,folder:root}})).json();
 const rev=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
 const snap=await(await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:rev.id,paths:['app.py','README.md'],request_id:crypto.randomUUID()}})).json();
 const c=await(await page.request.post(API+'/conversations',{data:{project_id:p.id}})).json();
 await page.request.post(API+'/selection',{data:{project_id:p.id,conversation_id:c.id}});await page.reload();
 const choice=page.getByRole('checkbox',{name:t.useSnapshot,exact:false});await expect(choice).not.toBeChecked();await choice.check();
 let posts=0;await page.route('**/api/conversations/*/runs',async route=>{posts++;const data=route.request().postDataJSON();expect(data.snapshot_id).toBe(snap.id);await route.fetch();await route.abort('failed');});
 await page.locator('textarea').fill('Inspect saved code');await page.getByRole('button',{name:t.send,exact:true}).click();
 await expect(page.locator('.snapshot-run')).toBeVisible();await page.reload();await expect(page.locator('.snapshot-run')).toContainText(t.snapshotState_fixture);expect(posts).toBe(1);
 await page.locator('.snapshot-run summary').click();await expect(page.locator('.snapshot-run')).toContainText(snap.id);await expect(page.locator('.snapshot-run')).toContainText('/workspace/mini-codex/');
 const saved=await(await page.request.get(API+'/conversations/'+c.id)).json();expect(saved.runs).toHaveLength(1);expect(saved.runs[0].snapshot_id).toBe(snap.id);expect(saved.runs[0].snapshot_verification).toBe('fixture');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);
});
test('CODE-03: preparation cancellation and ordinary chat remain separate',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
 const p=await(await page.request.post(API+'/projects',{data:{name:'Stop '+info.project.name,folder:root}})).json();const rev=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
 const snap=await(await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:rev.id,paths:['app.py'],request_id:crypto.randomUUID()}})).json();
 const c=await(await page.request.post(API+'/conversations',{data:{project_id:p.id}})).json();const run=await(await page.request.post(API+'/conversations/'+c.id+'/runs',{data:{prompt:'/snapshot-stop',request_id:crypto.randomUUID(),snapshot_id:snap.id}})).json();
 await page.request.post(API+'/runs/'+run.id+'/cancel',{data:{}});
 await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+c.id)).json()).runs[0].status).toBe('cancelled');
 const plain=await(await page.request.post(API+'/conversations/'+c.id+'/runs',{data:{prompt:'plain',request_id:crypto.randomUUID()}})).json();expect(plain.snapshot_id).toBeNull();expect(plain.environment_type).toBe('none');
});
