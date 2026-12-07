import {test,expect} from '@playwright/test';
import {labels,openChat} from './helpers';
const API='http://127.0.0.1:8765/api';
async function setup(page:any,local:boolean){
 let project_id=null;
 if(local){
  const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;
  const p=await(await page.request.post(API+'/projects',{data:{name:'Budget fixture',folder:root}})).json();project_id=p.id;
  const review=await(await page.request.post(API+'/projects/'+p.id+'/review',{data:{}})).json();
  await page.request.post(API+'/projects/'+p.id+'/snapshots',{data:{review_id:review.id,paths:['tests/test_demo.py'],request_id:crypto.randomUUID()}});
 }
 const c=await(await page.request.post(API+'/conversations',{data:{project_id}})).json();
 await page.request.post(API+'/selection',{data:{project_id,conversation_id:c.id}});await page.reload();
 return {get:async()=>await(await page.request.get(API+'/conversations/'+c.id)).json()};
}
for(const local of [true,false])test('BUD independent timeout, recovery and late approval '+local,async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const {get}=await setup(page,local);
 if(local){await page.getByRole('checkbox',{name:new RegExp(t.useSnapshot)}).check();await page.getByRole('button',{name:t.approvalExplain}).click();await page.getByRole('checkbox',{name:t.localEnable,exact:true}).check();await page.keyboard.press('Escape');}
 await page.locator('textarea').fill(local?'Request local tests':'/markdown-stop');await page.getByRole('button',{name:t.send,exact:true}).click();
 await expect.poll(async()=>(await get()).runs.length).toBe(1);
 await page.reload();
 await expect.poll(async()=>(await get()).runs[0]?.budget?.reason).toBe(local?'budgetApprovalTime':'budgetRunTime');
 const c=await get(),r=c.runs[0];expect(r.cancel_requested).toBe(true);expect(r.status).toBe('cancelled');expect(r.budget.input_keys).toHaveLength(1);
 if(local){expect(r.local_actions[0].execution_count).toBe(0);const a=r.local_actions[0];const late=await page.request.post(API+'/runs/'+r.id+'/local-actions/'+a.id+'/decision',{data:{decision:'approve',revision:a.revision}});expect(late.status()).toBe(409);}
 await page.reload();await expect(page.locator('.budget-card [role=alert]')).toContainText(local?t.budgetApprovalTime:t.budgetRunTime);
 await page.locator('.budget-card summary').click();await expect(page.getByText(t.budgetNote,{exact:true})).toBeVisible();
 expect((await get()).runs).toHaveLength(1);
 await page.locator('.budget-card').scrollIntoViewIfNeeded();
 if(info.project.name.endsWith('1160'))await page.screenshot({path:info.outputPath(local?'approval-timeout.png':'run-timeout.png')});
});
