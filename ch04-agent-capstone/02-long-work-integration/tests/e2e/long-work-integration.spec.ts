import {test, expect, type Page} from '@playwright/test';
import {spawn, type ChildProcess} from 'node:child_process';
import {once} from 'node:events';
import {mkdtemp, realpath, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {labels, send} from './helpers';

const api = 'http://127.0.0.1:8765/api';
const officialSource = 'https://developers.openai.com/api/docs/guides/agents-api/tools/mcp';
const constraint = 'Read only. Keep decision: service-origin HTTP. Preserve fixtures/policy.md#transport.';
let proc: ChildProcess | undefined;
let home: string;

async function start(boundary: string) {
  proc = spawn(process.env.MINI_CODEX_FIXTURE_PYTHON ?? 'python3',
    ['tests/support/long-work/serve_fixture.py', home, boundary],
    {stdio: 'ignore', env: {...process.env, PYTHONPATH: 'backend/src', OPENAI_API_KEY: ''}});
  await once(proc, 'spawn');
  await expect.poll(async () => {
    try {
      const health = await (await fetch(api+'/health')).json();
      return health.mode === 'fixture' && health.settings.sqlite_home === home;
    } catch {return false;}
  }).toBe(true);
}

async function stop() {
  if (!proc?.pid || proc.exitCode !== null || proc.signalCode !== null) return;
  const exit = once(proc, 'exit');
  expect(proc.kill('SIGTERM')).toBe(true);
  const [, signal] = await exit;
  expect(signal).toBe('SIGTERM');
}

async function restart(page: Page) {
  const before = proc!.pid;
  await stop();
  await expect.poll(() => fetch(api+'/health').then(()=>true,()=>false)).toBe(false);
  await start('none');
  expect(proc!.pid).not.toBe(before);
  await page.reload();
  return {before, after: proc!.pid};
}

test.beforeEach(async () => { home = await realpath(await mkdtemp(join(tmpdir(), 'mini-long-work-'))); });
test.afterEach(async () => {
  await stop();
  if (home) await rm(home, {recursive:true, force:true});
});

async function prepare(page: Page, lang: string) {
  const c = await (await page.request.post(api+'/conversations', {data:{}})).json();
  await page.addInitScript(({id, lang}) => {
    if (!sessionStorage.getItem('integration-initialized')) {
      localStorage.setItem('mini-codex-conversation', id);
      localStorage.setItem('mini-codex-language', lang);
      sessionStorage.setItem('integration-initialized', '1');
    }
  }, {id:c.id, lang});
  await page.goto('/');
  return c.id as string;
}

const snap = async (page:Page, cid:string) => (await page.request.get(api+'/conversations/'+cid)).json();
const goalData = async (page:Page, cid:string) => (await page.request.get(api+'/conversations/'+cid+'/goals')).json();

async function draftGoal(page: Page, lang: string, evidence = '') {
  const t = labels(lang);
  const card = page.getByRole('region', {name:t.goalTitle, exact:true});
  await card.getByRole('button', {name:t.goalNew, exact:true}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel(t.goalObjective, {exact:true}).fill('AGEXT-INT-T01 · MCP comparison');
  await dialog.getByLabel(t.goalCriteria, {exact:true}).fill('Preserve the reviewed decision and references. '+evidence);
  await dialog.getByLabel(t.goalConstraints, {exact:true}).fill(constraint);
  await dialog.getByRole('button',{name:t.goalSave,exact:true}).click();
  await card.getByRole('button',{name:t.goal_start,exact:true}).click();
  await expect(card.getByRole('button',{name:t.goal_continue,exact:true})).toBeEnabled();
  return card;
}

test('review recovered delegation and continue a fresh goal without rollover', async ({page}, info) => {
  const lang = info.project.name, t = labels(lang);
  await start('child');
  const delegated = await prepare(page, lang);
  await page.getByRole('button',{name:t.toolsSkills,exact:true}).click();
  const tools = page.getByRole('dialog',{name:t.toolsSkills,exact:true});
  await tools.getByRole('checkbox',{name:'OpenAI Docs',exact:true}).check();
  await tools.getByRole('checkbox',{name:t.delegationTitle,exact:true}).check();
  await tools.getByRole('button',{name:t.close,exact:true}).click();
  await send(page,'Compare official MCP transports. '+constraint,lang);
  await expect.poll(async () => (await snap(page,delegated)).runs[0]?.delegation?.child?.status).toBe('completed');
  const prior = (await snap(page,delegated)).runs[0];
  expect(prior.session_id).toBeNull();
  const pids = await restart(page);
  const delegation = page.getByRole('region',{name:t.delegationTitle,exact:true});
  await delegation.getByRole('button',{name:t.delegationContinue,exact:true}).click();
  await expect(delegation.getByRole('status')).toContainText(t.delegationPhase_completed);
  await delegation.locator('summary').click();
  const url = await delegation.getByRole('link',{name:'Official MCP documentation'}).getAttribute('href');
  expect(url).toBe(officialSource);
  const result = await snap(page,delegated);
  const parent = result.runs[0], child = parent.delegation.child;
  expect(result.runs).toHaveLength(1);
  expect(child.id).toBe(prior.delegation.child.id);
  expect(child.session_id).toBe(prior.delegation.child.session_id);
  expect(child.turn_id).toBe(prior.delegation.child.turn_id);
  expect(child.text).toBe(prior.delegation.child.text);
  expect(child.text).toContain('Service-origin HTTP runs from OpenAI without an environment.');
  expect(parent.delegation.ledger.reserved.inputs).toBe(2);
  expect(parent.delegation.ledger.tokens).toBe(200);
  await page.screenshot({path:info.outputPath('delegation-recovered.png')});
  const reference = 'Reviewed service-origin HTTP. '+url+' Run '+child.id+
    ' SHA-256 '+createHash('sha256').update(JSON.stringify(child.text)).digest('hex');
  const fresh = await (await page.request.post(api+'/conversations',{data:{}})).json();
  await page.request.post(api+'/selection',{data:{project_id:null,conversation_id:fresh.id}});
  await page.evaluate(id=>localStorage.setItem('mini-codex-conversation',id),fresh.id);
  await page.reload();
  const goalCard = await draftGoal(page,lang,reference);
  await goalCard.getByRole('button',{name:t.goal_continue,exact:true}).click();
  await expect(goalCard.getByRole('button',{name:t.goal_confirm_complete,exact:true})).toBeEnabled();
  const cid = fresh.id;
  const goal = await goalData(page,cid);
  const final = await snap(page,cid);
  expect(final.runs).toHaveLength(2);
  expect(final.runs[0].session_id).toBe(final.runs[1].session_id);
  expect(final.runs[0].turn_id).not.toBe(final.runs[1].turn_id);
  for (const row of final.runs) {
    expect(row.prompt).toContain(reference);
    expect(row.prompt).toContain(constraint);
  }
  expect(goal.automatic_dispatch).toBe(false);
  expect(goal.fixture_auto_followup).toBe(false);
  expect(goal.validation_auto_followup).toBe(false);
  await page.screenshot({path:info.outputPath('handoff-goal.png')});
  await writeFile(info.outputPath('evidence.json'),JSON.stringify({pids,prior,result,goal,final},null,2));
});

for (const boundary of ['prepared','unknown']) {
  test(`direct goal after ${boundary} process restart`, async ({page}, info) => {
    const lang = info.project.name, t = labels(lang);
    await start(boundary);
    const cid = await prepare(page,lang);
    const card = await draftGoal(page,lang);
    await card.getByRole('button',{name:t.goal_continue,exact:true}).click();
    await expect.poll(async()=> (await snap(page,cid)).runs[1]?.submission_state).toBe(boundary==='unknown'?'submitting':'prepared');
    const before = await snap(page,cid);
    expect(before.runs).toHaveLength(2);
    const runIds = before.runs.map((r:{id:string})=>r.id);
    const messageKeys = before.messages.map((m:{submission_key:string})=>m.submission_key);
    const pids = await restart(page);
    const recovered = await snap(page,cid);
    expect(recovered.runs.map((r:{id:string})=>r.id)).toEqual(runIds);
    expect(recovered.messages.map((m:{submission_key:string})=>m.submission_key)).toEqual(messageKeys);
    expect(recovered.runs[1].turn_id).toBeNull();
    expect(recovered.runs[1].budget.input_keys).toEqual([]);
    const retry = card.getByRole('button',{name:t.goal_retry_prepared,exact:true});
    let requestCheck: object;
    if (boundary==='prepared') {
      await expect(retry).toBeEnabled();
      await page.screenshot({path:info.outputPath('prepared-restart.png')});
      const request = page.waitForRequest(r=>r.method()==='POST' && r.url().includes('/goals/') && r.postDataJSON()?.action==='retry_prepared');
      await retry.click();
      const sent = await request;
      await expect(card.getByRole('button',{name:t.goal_confirm_complete,exact:true})).toBeEnabled();
      const replay = await page.request.post(sent.url(),{data:sent.postDataJSON()});
      expect(replay.status()).toBe(200);
      const result = await replay.json();
      expect(result.steps[1].run_id).toBe(runIds[1]);
      requestCheck = {status:replay.status(), request:sent.postDataJSON(), runId:result.steps[1].run_id};
    } else {
      await expect(retry).toHaveCount(0);
      await expect(card.getByRole('button',{name:t.goal_continue,exact:true})).toBeDisabled();
      const data = await goalData(page,cid), goal = data.goals[0];
      expect(goal.steps[1].intent.state).toBe('unknown');
      const action = {action:'retry_prepared', request_id:crypto.randomUUID(), expected_revision:goal.revision};
      const response = await page.request.post(api+'/goals/'+goal.id+'/actions',{data:action});
      expect(response.status()).toBe(409);
      expect((await response.json()).error).toBe('goalResultUnknown');
      const blocked = await page.request.post(api+'/goals/'+goal.id+'/actions',{data:{
        ...action, action:'continue', request_id:crypto.randomUUID(), decision_version:goal.decisions[0].version,
      }});
      expect(blocked.status()).toBe(200);
      expect((await blocked.json()).reason).toBe('goalResultUnknown');
      requestCheck = {retryStatus:response.status(), continueStatus:blocked.status(), reason:'goalResultUnknown'};
      await expect(card.getByText(t.goalResultUnknown,{exact:true})).toBeVisible();
    }
    const final = await snap(page,cid);
    const goal = await goalData(page,cid);
    expect(final.runs.map((r:{id:string})=>r.id)).toEqual(runIds);
    expect(final.messages.map((m:{submission_key:string})=>m.submission_key)).toEqual(messageKeys);
    expect(final.runs.every((r:{delegation:unknown})=>!r.delegation)).toBe(true);
    expect(final.runs[1].prompt).toContain(constraint);
    expect(goal.goals[0].reserved).toEqual({steps:2, inputs:2, sessions:1});
    expect(goal.automatic_dispatch).toBe(false);
    expect(goal.validation_auto_followup).toBe(false);
    if (boundary==='prepared') {
      expect(final.runs[1].session_id).toBe(final.runs[0].session_id);
      expect(final.runs[1].turn_id).not.toBe(final.runs[0].turn_id);
      expect(final.runs[1].budget.input_keys).toEqual([final.runs[1].id]);
    } else {
      expect(final.runs[1].turn_id).toBeNull();
      expect(final.runs[1].budget.input_keys).toEqual([]);
      expect(goal.goals[0].steps[1].intent.state).toBe('unknown');
    }
    await page.screenshot({path:info.outputPath('direct-'+boundary+'.png')});
    await writeFile(info.outputPath('evidence.json'), JSON.stringify({pids,before,recovered,final,goal,requestCheck},null,2));
  });
}
