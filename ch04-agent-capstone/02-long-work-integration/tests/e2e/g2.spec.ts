import {test,expect,type Page} from '@playwright/test';
import {spawn,type ChildProcess} from 'node:child_process';
import {once} from 'node:events';
import {resolve} from 'node:path';
import {labels} from './helpers';

const api='http://127.0.0.1:8765/api';
let backend:ChildProcess;
let db:string;

async function startBackend() {
  backend=spawn(process.env.MINI_CODEX_FIXTURE_PYTHON ?? 'python3',[
    'backend/src/mini_codex_backend/server.py','--fixture','--goal-auto-fixture',
    '--config','tests/e2e/fixtures/mcp.toml','--sqlite-home',db,
  ],{stdio:'ignore',env:{...process.env,OPENAI_API_KEY:''}});
  await expect.poll(async()=> {
    try{
      const response=await fetch(api+'/health');
      if(!response.ok)return false;
      const health=await response.json();
      return health.mode==='fixture' && resolve(health.settings.sqlite_home)===resolve(db);
    }catch{return false;}
  }).toBe(true);
}

async function stopBackend() {
  if(backend?.exitCode===null && backend.signalCode===null){
    const exited=once(backend,'exit');
    backend.kill('SIGTERM');
    await exited;
  }
}

test.beforeEach(async()=>{db='test-results/g2-'+crypto.randomUUID();await startBackend();});
test.afterEach(stopBackend);

async function ready(page:Page,locale:string) {
  const c=await (await page.request.post(api+'/conversations',{data:{}})).json();
  await (await page.request.post(api+'/conversations/'+c.id+'/goals',{data:{
    objective:'Verify bounded automatic follow-up',completion_criteria:'A checklist',constraints:'Fixture only',
    request_id:crypto.randomUUID(),
  }})).json();
  await page.addInitScript(({id,locale})=>{
    localStorage.setItem('mini-codex-conversation',id);
    localStorage.setItem('mini-codex-language',locale);
  },{id:c.id,locale});
  await page.goto('/');
  const t=labels(locale), card=page.getByRole('region',{name:t.goalTitle,exact:true});
  await card.getByRole('button',{name:t.goal_start,exact:true}).click();
  await card.getByRole('button',{name:t.goal_fixture_auto_allow,exact:true}).click();
  await expect(card.getByText(t.goalAutoRemaining,{exact:false})).toBeVisible();
  const runs=async()=> (await (await page.request.get(api+'/conversations/'+c.id)).json()).runs;
  return {t,card,runs};
}

test('same Session, one automatic follow-up, and reload',async({page},info)=>{
  const {t,card,runs}=await ready(page,info.project.name);
  await expect(card.getByRole('button',{name:t.goal_confirm_complete,exact:true})).toBeEnabled({timeout:15000});
  const rows=await runs();
  expect(rows).toHaveLength(2);
  expect(rows[1].session_id).toBe(rows[0].session_id);
  expect(rows[1].source).toBe('fixture_auto_continue');
  expect(rows[1].turn_id).not.toBe(rows[0].turn_id);
  await page.reload();
  await expect(card.getByText(t.goalAutoState_settled,{exact:false})).toBeVisible();
  expect(await runs()).toHaveLength(2);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(900);
  await page.screenshot({path:info.outputPath('settled.png')});
});

test('revoke before submission',async({page},info)=>{
  const {t,card,runs}=await ready(page,info.project.name);
  await card.getByRole('button',{name:t.goal_fixture_auto_revoke,exact:true}).click();
  await expect(card.getByText(t.goalAutoRevoked,{exact:true})).toBeVisible();
  await expect.poll(async()=> (await runs()).length,{timeout:10000}).toBe(1);
  await page.screenshot({path:info.outputPath('revoked.png')});
  await new Promise(resolve=>setTimeout(resolve,9000));
  expect(await runs()).toHaveLength(1);
});

test('server restart disarms the persisted permission without submission',async({page},info)=>{
  const {t,card,runs}=await ready(page,info.project.name);
  await stopBackend();
  await startBackend();
  await expect(card.getByText(t.goalAutoState_disarmed,{exact:false})).toBeVisible();
  await expect(card.getByRole('button',{name:t.goal_fixture_auto_revoke,exact:true})).toHaveCount(0);
  await new Promise(resolve=>setTimeout(resolve,9000));
  expect(await runs()).toHaveLength(1);
  await page.screenshot({path:info.outputPath('restart.png')});
});
