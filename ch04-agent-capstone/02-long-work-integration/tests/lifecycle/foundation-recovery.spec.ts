import {test,expect} from '@playwright/test';
import {spawn,type ChildProcess} from 'node:child_process';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {labels,openChat,send} from '../e2e/helpers';
const API='http://127.0.0.1:8765/api';
test('BASE-07 backend restart and fresh page preserve reservations and never replay',async({page,context},info)=>{
 const home=await mkdtemp(join(tmpdir(),'mini-foundation-recovery-'));let child:ChildProcess|undefined;
 const start=async()=>{
  try{await page.request.get(API+'/health',{timeout:500});throw Error('occupied');}catch(e){if(String(e).includes('occupied'))throw e;}
  child=spawn('python3', ['backend/src/mini_codex_backend/server.py','--fixture','--config','tests/e2e/fixtures/empty.toml','--sqlite-home',home],{detached:true,stdio:'ignore',env:{...process.env,OPENAI_API_KEY:''}});
  await expect.poll(async()=>{try{return (await page.request.get(API+'/health',{timeout:500})).status();}catch{return 0;}}).toBe(200);
 };
 const stop=async()=>{if(child?.pid&&child.exitCode===null){process.kill(-child.pid!,'SIGINT');await expect.poll(()=>child!.exitCode!==null||child!.signalCode!==null).toBe(true);}child=undefined;};
 try{
  await start();const locale=info.project.use.locale!,t=labels(locale);await openChat(page,locale);await send(page,'Preserve constraints and source.',locale);
  const card=page.getByRole('region',{name:t.foundationTitle,exact:true});const click=async(k:string)=>card.getByRole('button',{name:t['foundation_'+k],exact:true}).click();
  await click('create');await click('ready');await click('start');await click('dispatch');await click('pause');
  const w=await(await page.request.get(API+'/workspace')).json(),cid=w.selection.conversation_id;
  const before=await(await page.request.get(API+'/conversations/'+cid+'/foundation')).json();
  await stop();await expect(card).toContainText(t.foundationOffline);
  await page.screenshot({path:`docs/screenshots/long-work-foundation/browser-${info.project.name}-offline.png`});
  await start();await expect(card.getByRole('status').filter({hasText:t.foundationState_paused_user})).toBeVisible();
  await expect(card).not.toContainText(t.foundationOffline);
  const fresh=await context.browser()!.newContext({locale});const restored=await fresh.newPage();await restored.goto('/');
  await expect(restored.locator('.foundation-card')).toBeVisible();
  const after=await(await page.request.get(API+'/conversations/'+cid+'/foundation')).json();expect(after.records).toEqual(before.records);
  expect(after.goals[0].reserved.inputs).toBe(1);expect(after.goals[0].deadline_at).toBe(before.goals[0].deadline_at);
  expect(after.records.filter((r:any)=>r.state==='submitted')).toHaveLength(1);
  await restored.screenshot({path:`docs/screenshots/long-work-foundation/browser-${info.project.name}-restart.png`});await fresh.close();
 }finally{await stop();await rm(home,{recursive:true,force:true});}
});
