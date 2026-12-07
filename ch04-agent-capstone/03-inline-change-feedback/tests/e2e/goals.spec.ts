import {test,expect} from '@playwright/test';
import {labels,openChat} from './helpers';
import {mkdir} from 'node:fs/promises';
const API='http://127.0.0.1:8765/api';
const OUT=process.env.MINI_CODEX_GOAL_SCREENSHOTS || 'test-results/goal-screenshots';
async function setup(page:any,locale:string){const c=await(await page.request.post(API+'/conversations',{data:{}})).json();await page.addInitScript(({cid,lang}:any)=>{localStorage.setItem('mini-codex-conversation',cid);localStorage.setItem('mini-codex-language',lang);},{cid:c.id,lang:locale});await page.goto('/');return c;}
for(const scenario of ['continue','cancel','deadline'])test('G1 '+scenario,async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);const c=await setup(page,locale);const card=page.getByRole('region',{name:t.goalTitle,exact:true});
 await card.getByRole('button',{name:t.goalNew,exact:true}).click();const dialog=page.getByRole('dialog');await dialog.getByLabel(t.goalObjective,{exact:true}).fill('Compare MCP service and environment connections');await dialog.getByLabel(t.goalCriteria,{exact:true}).fill('Official source and comparison checklist');await dialog.getByLabel(t.goalConstraints,{exact:true}).fill('Read only. Keep original goal and source references.');if(scenario==='deadline')await dialog.getByLabel(t.goalSeconds,{exact:true}).fill('1');
 await mkdir(OUT,{recursive:true});await page.screenshot({path:`${OUT}/browser-${info.project.name}-${scenario}-draft.png`});
 await dialog.getByRole('button',{name:t.goalSave,exact:true}).click();await expect(card.getByRole('button',{name:t.goal_start,exact:true})).toBeVisible();
 expect((await(await page.request.get(API+'/conversations/'+c.id)).json()).runs).toHaveLength(0);
 if(scenario==='continue'){
  await card.getByRole('button',{name:t.goalEditDraft,exact:true}).click();const edit=page.getByRole('dialog');await expect(edit).toBeVisible();
  await expect(edit.getByLabel(t.goalSeconds,{exact:true})).toBeDisabled();await expect(edit.getByLabel(t.goalMaxSteps,{exact:true})).toBeDisabled();
  await edit.getByLabel(t.goalObjective,{exact:true}).fill('Compare MCP service and environment connections (reviewed)');await edit.getByRole('button',{name:t.goalSave,exact:true}).click();await expect(edit).not.toBeVisible();
 }
 await card.getByRole('button',{name:t.goal_start,exact:true}).click();
 if(scenario==='continue'){
  await expect(card.getByRole('button',{name:t.goal_continue,exact:true})).toBeEnabled();await page.screenshot({path:`${OUT}/browser-${info.project.name}-awaiting-continue.png`});
  await page.reload();await expect(card.getByRole('button',{name:t.goal_continue,exact:true})).toBeEnabled();expect((await(await page.request.get(API+'/conversations/'+c.id)).json()).runs).toHaveLength(1);
  const goalState=await(await page.request.get(API+'/conversations/'+c.id+'/goals')).json();
  expect(goalState.automatic_dispatch).toBe(false);
  await card.getByRole('button',{name:t.goal_continue,exact:true}).click();await expect(card.getByRole('button',{name:t.goal_confirm_complete,exact:true})).toBeEnabled();await card.getByRole('button',{name:t.goal_confirm_complete,exact:true}).click();await expect(card.getByRole('status')).toContainText(t.foundationState_completed);
  const snapshot=await(await page.request.get(API+'/conversations/'+c.id)).json();expect(snapshot.runs).toHaveLength(2);expect(snapshot.runs[0].session_id).toBe(snapshot.runs[1].session_id);
 }else if(scenario==='cancel'){
  await card.getByRole('button',{name:t.goal_cancel,exact:true}).click();await expect.poll(async()=>{const data=await(await page.request.get(API+'/conversations/'+c.id+'/goals')).json();return data.goals[0].state;}).toBe('cancelled');await expect(card.getByRole('status')).toContainText(t.foundationState_cancelled);
 }else{
  await expect(card.getByRole('button',{name:t.goal_continue,exact:true})).toBeDisabled();await expect.poll(async()=>{const data=await(await page.request.get(API+'/conversations/'+c.id+'/goals')).json();return data.goals[0].state;}).toBe('paused_budget');await expect(card.getByRole('status')).toContainText(t.foundationState_paused_budget);
 }
 await page.screenshot({path:`${OUT}/browser-${info.project.name}-${scenario}-result.png`});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(info.project.use.viewport!.width);
});

test('G1 navigation releases composer in a different ordinary conversation',async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);const c=await setup(page,locale);
 const made=await page.request.post(API+'/conversations/'+c.id+'/goals',{data:{request_id:crypto.randomUUID(),objective:'Read docs then compare',completion_criteria:'Checklist',constraints:'Read only'}});const g=await made.json();
 await page.request.post(API+'/goals/'+g.id+'/actions',{data:{request_id:crypto.randomUUID(),action:'start',expected_revision:g.revision}});
 const card=page.getByRole('region',{name:t.goalTitle,exact:true});await expect(card.getByRole('button',{name:t.goal_continue,exact:true})).toBeEnabled();
 await page.getByRole('button',{name:t.newChat,exact:true}).click();
 await page.getByRole('textbox',{name:t.placeholder,exact:true}).fill('Explain streaming briefly.');await expect(page.getByRole('button',{name:t.send,exact:true})).toBeEnabled();
 await page.getByRole('button',{name:t.send,exact:true}).click();await expect(page.locator('[data-run-id]')).toHaveCount(1);
 const old=await(await page.request.get(API+'/conversations/'+c.id+'/goals')).json();expect(old.goals[0].reserved.inputs).toBe(1);expect(old.goals[0].state).toBe('awaiting_user');
});

for(const reason of ['goalHistoryConflict','goalDeadline'])test('late previous-step audit cannot hide the current proposal or enable completion '+reason,async({page},info)=>{
 const t=labels(info.project.use.locale!),c=await setup(page,info.project.use.locale!);
 let g=await(await page.request.post(API+'/conversations/'+c.id+'/goals',{data:{request_id:crypto.randomUUID(),objective:'Read docs then compare',completion_criteria:'Checklist',constraints:'Read only'}})).json();
 const refresh=async()=>((await(await page.request.get(API+'/conversations/'+c.id+'/goals')).json()).goals[0]);
 await page.request.post(API+'/goals/'+g.id+'/actions',{data:{request_id:crypto.randomUUID(),action:'start',expected_revision:g.revision}});
 await expect.poll(async()=>{g=await refresh();return g.decisions.length;}).toBe(1);
 await page.request.post(API+'/goals/'+g.id+'/actions',{data:{request_id:crypto.randomUUID(),action:'continue',expected_revision:g.revision,decision_version:g.decisions[0].version}});
 await expect.poll(async()=>{g=await refresh();return g.decisions.length;}).toBe(2);
 const current=g.decisions[1];
 const projected={...g,revision:g.revision+1,reason,state:reason==='goalDeadline'?'paused_budget':g.state,decisions:[...g.decisions,{...g.decisions[0],version:3,valid:false,summary:'OLD STEP CONFLICT'}]};
 // UI projection fixture only; the Python regression exercises actual durable invalidation.
 await page.route('**/api/conversations/'+c.id+'/goals',route=>route.fulfill({json:{goals:[projected],automatic_dispatch:false,defaults:g.limits,fixture:true}}));
 await page.reload();const card=page.getByRole('region',{name:t.goalTitle,exact:true});
 await expect(card).toContainText(t.goalHistoryConflict);
 await expect(card.locator('.goal-proposal')).toContainText(current.summary);
 await expect(card.locator('.goal-proposal a[href="#run-'+current.source_run_id+'"]')).toBeVisible();
 await expect(card).not.toContainText('OLD STEP CONFLICT');
 await expect(card.getByRole('button',{name:t.goal_confirm_complete,exact:true})).toBeDisabled();
 await expect(card.getByRole('button',{name:t.goal_revise_proposal,exact:true})).toBeDisabled();
 await mkdir(OUT,{recursive:true});await page.screenshot({path:`${OUT}/browser-${info.project.name}-history-conflict-${reason}.png`});
});
