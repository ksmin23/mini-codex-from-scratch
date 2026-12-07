import {test,expect} from '@playwright/test';
import {labels,openChat} from './helpers';
const API='http://127.0.0.1:8765/api';
async function setup(page:any){
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
 const p=await(await page.request.post(API+'/projects',{data:{name:'Trusted local tests',folder:root}})).json();
 const review=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
 const snap=await(await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:review.id,paths:['tests/test_demo.py'],request_id:crypto.randomUUID()}})).json();
 const c=await(await page.request.post(API+'/conversations',{data:{project_id:p.id}})).json();
 await page.request.post(API+'/selection',{data:{project_id:p.id,conversation_id:c.id}});
 await page.reload();return {c,snap,get:async()=>(await(await page.request.get(API+'/conversations/'+c.id)).json()).runs.at(-1)};
}
for(const decision of ['approve','deny'])test('LTA approval/reload/'+decision,async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {get}=await setup(page);
 await page.getByRole('checkbox',{name:new RegExp(t.useSnapshot)}).check();
 await page.getByRole('button',{name:t.approvalExplain}).click();await page.getByRole('checkbox',{name:t.localEnable,exact:true}).check();await page.keyboard.press('Escape');
 await page.locator('textarea').fill('Request local project tests. Wait for approval.');await page.getByRole('button',{name:t.send,exact:true}).click();
 await expect(page.getByText(t.localState_pending,{exact:true})).toBeVisible();
 await expect(page.getByText(t.localWaitUsage,{exact:true})).toBeVisible();
 const before=await get();expect(before.local_actions[0].execution_count).toBe(0);
 await page.reload();await expect(page.getByText(t.localState_pending,{exact:true})).toBeVisible();
 expect((await get()).local_actions[0].id).toBe(before.local_actions[0].id);
 await page.getByRole('button',{name:decision==='approve'?t.localApprove:t.localDeny,exact:true}).click();
 await expect.poll(async()=>(await get()).status).toBe('completed');
 const row=(await get()).local_actions[0];expect(row.execution_count).toBe(decision==='approve'?1:0);
 expect(row.delivery).toBe('confirmed');expect(row.state).toBe(decision==='approve'?'completed':'denied');
 if(decision==='approve'){expect(row.result.tests).toBe('passed');await expect(page.getByText(t.localTests_passed,{exact:true})).toBeVisible();}
 else await expect(page.getByText(t.localState_denied,{exact:true})).toBeVisible();
 await page.reload();expect((await get()).local_actions[0].execution_count).toBe(decision==='approve'?1:0);
});
