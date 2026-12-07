import {test,expect} from '@playwright/test';
import {openChat,labels} from './helpers';
const API='http://127.0.0.1:8765/api';
for(const mode of ['auto_review','none'] as const){
test('CODE-04/05: explicit coding choice, lost response, reload, preview and download · '+mode,async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
 const p=await(await page.request.post(API+'/projects',{data:{name:'Coding '+info.project.name,folder:root}})).json();
 const rev=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
 const snap=await(await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:rev.id,paths:['app.py'],request_id:crypto.randomUUID()}})).json();
 const c=await(await page.request.post(API+'/conversations',{data:{project_id:p.id}})).json();await page.request.post(API+'/selection',{data:{project_id:p.id,conversation_id:c.id}});await page.reload();
 await page.getByRole('checkbox',{name:t.useSnapshot,exact:false}).check();const choice=page.getByRole('checkbox',{name:t.codingExercise});await expect(choice).not.toBeChecked();await choice.check();
 await page.getByRole('button',{name:t.approvalExplain}).click();await page.getByRole('menuitemradio',{name:new RegExp(mode==='none'?t.approvalNone:t.approvalAuto)}).click();
 let posts=0;await page.route('**/api/conversations/*/runs',async route=>{posts++;expect(route.request().postDataJSON().coding_task).toBe(true);expect(route.request().postDataJSON().review).toBe(mode);await route.fetch();await route.abort('failed');});
 await page.locator('textarea').fill('Fix empty name');await page.getByRole('button',{name:t.send,exact:true}).click();
 await expect(page.getByRole('region',{name:t.codingResult})).toContainText(t.coding_fixture);await page.reload();
 const card=page.getByRole('region',{name:t.codingResult});await expect(card).toContainText(t.coding_fixture);expect(posts).toBe(1);
 const saved=await(await page.request.get(API+'/conversations/'+c.id)).json();expect(saved.runs).toHaveLength(1);expect(saved.runs[0].approval_confirmed).toBeNull();expect(saved.runs[0].approval_requested).toBe(mode);
 await page.getByRole('button',{name:new RegExp(t.artifacts+' \\(')}).click();await expect(page.locator('.artifact-panel')).toContainText('Fixture coding result');
 const download=page.waitForEvent('download');await page.getByRole('button',{name:t.downloadDocument,exact:true}).click();expect((await download).suggestedFilename()).toBe('coding-result.md');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);
});
test('CODE-04/05: cancel coding preparation, preserve requested policy, no manual approval · '+mode,async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
 const p=await(await page.request.post(API+'/projects',{data:{name:'Cancel coding '+info.project.name,folder:root}})).json();const rev=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
 const snap=await(await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:rev.id,paths:['app.py'],request_id:crypto.randomUUID()}})).json();const c=await(await page.request.post(API+'/conversations',{data:{project_id:p.id}})).json();
 const r=await(await page.request.post(API+'/conversations/'+c.id+'/runs',{data:{prompt:'/snapshot-stop',request_id:crypto.randomUUID(),snapshot_id:snap.id,coding_task:true,review:mode}})).json();
 await page.request.post(API+'/runs/'+r.id+'/cancel',{data:{}});await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+c.id)).json()).runs[0].status).toBe('cancelled');
 await page.getByRole('button',{name:t.executionOptions}).click();await expect(page.getByRole('combobox',{name:t.approvalMode})).toHaveCount(0);await page.keyboard.press('Escape');await page.getByRole('button',{name:t.approvalExplain}).click();await expect(page.getByRole('menu',{name:t.approvalMenu})).toContainText(t.approvalLimits);
});
}
