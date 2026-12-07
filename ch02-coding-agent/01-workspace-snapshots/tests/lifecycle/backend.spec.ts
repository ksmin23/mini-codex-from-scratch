import { test as base, expect, type APIRequestContext } from '@playwright/test';
import { spawn, type ChildProcess } from 'node:child_process';
import { mkdtemp, writeFile, rm, mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { createConnection } from 'node:net';
import { expectRenderedAnswer, labels, openChat, send, createProject } from '../e2e/helpers';
import { readFileSync } from 'node:fs';

const API = 'http://127.0.0.1:8765/api';
async function listening() {
  return new Promise<boolean>(resolve => {
    const socket = createConnection({ host: '127.0.0.1', port: 8765 });
    socket.setTimeout(1000);
    socket.once('connect', () => { socket.destroy(); resolve(true); });
    socket.once('error', () => { socket.destroy(); resolve(false); });
    socket.once('timeout', () => { socket.destroy(); resolve(true); });
  });
}
class Backend {
  private child?: ChildProcess;
  constructor(readonly config: string, readonly request: APIRequestContext) {}
  async start(toml = '', home = join(this.config, '..', 'data'), folder?:string) {
    if (await listening()) throw new Error('Port 8765 is occupied; refusing to reuse or stop an existing server.');
    await writeFile(this.config, toml);
    this.child = spawn('python3', [
      'backend/src/mini_codex_backend/server.py', '--fixture', '--config', this.config,...(folder?['--workspace-fixture-root',folder]:[])], {
      detached: process.platform !== 'win32', stdio: 'ignore',
      env: { ...process.env, OPENAI_API_KEY: '', MINI_CODEX_SQLITE_HOME: home, MINI_CODEX_MODEL: 'fixture-test-model', MINI_CODEX_REQUEST_TIMEOUT_SECONDS: '45' },
    });
    this.child.on('error', () => {}); // Poll below reports startup failure without raw credential-bearing logs.
    await expect.poll(async () => {
      if (this.child?.exitCode != null || this.child?.signalCode != null || !this.child?.pid) return false;
      try { return [200, 503].includes((await this.request.get(API + '/health')).status()); }
      catch { return false; }
    }).toBe(true);
  }
  async stop() {
    const child = this.child;
    if (!child?.pid) return;
    if (child.exitCode == null && child.signalCode == null) {
      if (process.platform === 'win32') child.kill();
      else process.kill(-child.pid, 'SIGINT'); // Only the process group created by this fixture.
      await expect.poll(() => child.exitCode != null || child.signalCode != null).toBe(true);
    }
    this.child = undefined;
    await expect.poll(listening).toBe(false);
  }
}
const test = base.extend<{ backend: Backend }>({
  backend: async ({ request }, use) => {
    const dir = await mkdtemp(join(tmpdir(), 'mini-codex-lifecycle-'));
    const backend = new Backend(join(dir, 'config.toml'), request);
    try { await use(backend); }
    finally { await backend.stop(); await rm(dir, { recursive: true, force: true }); }
  },
});

test('LAB01-05: invalid config blocks UI, is redacted, and restart repairs it', async ({ page, backend, request }, info) => {
  const locale = info.project.use.locale!;
  const t = labels(locale);
  await backend.start('model = ["SECRET_CONFIG_CANARY"]\n');
  await openChat(page, locale);
  await expect(page.getByRole('alert')).toContainText(t.configInvalid);
  await expect(page.getByRole('alert')).toContainText(backend.config);
  await expect(page.getByRole('alert')).toContainText('model');
  await expect(page.locator('body')).not.toContainText('SECRET_CONFIG_CANARY');
  await expect(page.locator('textarea')).toBeDisabled();
  await expect(page.getByRole('button', { name: t.send, exact: true })).toBeDisabled();
  expect((await request.post(API + '/conversations', { data: {} })).status()).toBe(503);
  await backend.stop();
  await backend.start();
  await page.reload(); // Settings are loaded at backend startup; the app re-queries on reconnect.
  await expect(page.getByRole('alert')).toHaveCount(0);
  await send(page, '설정 복구 후 질문', locale);
  await expect(page.locator('article').getByRole('status')).toContainText(t.completed);
});

test('LAB01-06: tab close restores active Run; actual backend restart preserves saved chat', async ({ page, context, backend, request }, info) => {
  const locale = info.project.use.locale!;
  const t = labels(locale);
  await backend.start();
  await openChat(page, locale);
  await send(page, '/markdown-stop', locale);
  await expect(page.locator('article pre')).toContainText('    return "');
  const rid = (await page.locator('article').getAttribute('data-run-id'))!;
  const cid = await page.evaluate(() => localStorage.getItem('mini-codex-conversation'));
  await page.close();
  const restored = await context.newPage();
  await restored.goto('/');
  const row = restored.locator(`article[data-run-id="${rid}"]`);
  await expect(row.getByRole('status')).toContainText(t.running);
  expect(await restored.evaluate(() => localStorage.getItem('mini-codex-conversation'))).toBe(cid);
  await row.getByRole('button', { name: t.stop, exact: true }).click();
  await expect(row.getByRole('status')).toContainText(t.cancelled);
  expect((await (await request.get(`${API}/runs/${rid}`)).json()).status).toBe('cancelled');
  await backend.stop();
  await backend.start();
  await restored.reload();
  await expect(restored.getByRole('alert')).toHaveCount(0);
  await expect(restored.locator('article')).toHaveCount(1);
  await expect(restored.locator('article').getByRole('status')).toContainText(t.cancelled);
  expect((await request.get(`${API}/runs/${rid}`)).status()).toBe(200);
  await restored.getByRole('button', { name: t.newChat, exact: true }).click();
  await send(restored, '재시작 후 새 대화', locale);
  await expect(restored.locator('article').getByRole('status')).toContainText(t.completed);
  expect(await restored.evaluate(() => localStorage.getItem('mini-codex-conversation'))).not.toBe(cid);
  await expectRenderedAnswer(restored.locator('.answer'), readFileSync('examples/markdown/answer.md', 'utf8'), locale);
});

test('LAB02-03: backend restart preserves project, selected chat, options and interrupted output', async ({page,context,backend,request},info)=>{
  const locale=info.project.use.locale!; const t=labels(locale);
  await backend.start(); await openChat(page,locale);
  await createProject(page,'Restart project',locale);
  await send(page,'/markdown-stop',locale);
  await expect(page.locator('article pre')).toContainText('    return "');
  const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
  const original=await (await request.get(`${API}/conversations/${cid}`)).json();
  await backend.stop(); await backend.start();
  // A fresh context proves selection comes from SQLite, not browser localStorage.
  const fresh=await context.browser()!.newContext({locale});
  try {
    const restored=await fresh.newPage(); await restored.goto('/');
    await expect(restored.locator('article')).toHaveCount(1);
    await expect(restored.locator('article').getByRole('status')).toContainText(t.failed);
    await expect(restored.getByRole('alert')).toHaveText(t.fixtureInterrupted);
    await expect(restored.getByRole('button',{name:'▱ Restart project',exact:true})).toHaveAttribute('aria-pressed','true');
    const snap=await (await request.get(`${API}/conversations/${cid}`)).json();
    expect(snap.runs[0].id).toBe(original.runs[0].id);
    expect(snap.runs[0].text).toBe(original.runs[0].text);
    expect(snap.runs[0].settings).toEqual(original.runs[0].settings);
    expect(snap.messages[0].submission_key).toBe(original.messages[0].submission_key);
    await send(restored,'후속 요청',locale);
    await expect(restored.locator('article').last().getByRole('status')).toContainText(t.completed);
  } finally { await fresh.close(); }
});

test('LAB02-04: invalid storage directory blocks writes and recovers with a valid path', async({page,backend,request},info)=>{
  const locale=info.project.use.locale!; const t=labels(locale);
  await backend.start('',backend.config);
  await openChat(page,locale);
  await expect(page.getByRole('alert')).toContainText('sqlite_home');
  await expect(page.getByRole('alert')).toContainText(t.configInvalid);
  await expect(page.locator('textarea')).toBeDisabled();
  expect((await request.post(API+'/conversations',{data:{}})).status()).toBe(503);
  await backend.stop(); await backend.start(); await page.reload();
  await expect(page.getByRole('alert')).toHaveCount(0);
  await send(page,'storage repaired',locale);
  await expect(page.locator('article').getByRole('status')).toContainText(t.completed);
});

test('STEER-03: backend restart retains accepted instruction and never replays it',async({page,backend,request},info)=>{
  const locale=info.project.use.locale!;const t=labels(locale);
  await backend.start();await openChat(page,locale);await send(page,'/markdown-stop',locale);
  await page.locator('textarea').fill('Keep the result concise');
  await page.getByRole('button',{name:t.steerSend,exact:true}).click();
  await expect(page.locator('.steering-message')).toContainText(t.delivery_accepted);
  const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
  const before=await(await request.get(`${API}/conversations/${cid}`)).json();
  await backend.stop();await backend.start();await page.reload();
  await expect(page.locator('.steering-message')).toHaveCount(1);
  await expect(page.locator('article').getByRole('status')).toContainText(t.failed);
  const after=await(await request.get(`${API}/conversations/${cid}`)).json();
  expect(after.messages[1]).toEqual(before.messages[1]);expect(after.runs).toHaveLength(1);
});

test('COMPACT-RECOVERY: mode change preserves historical runs; new runs snapshot the new config',async({page,backend,request},info)=>{
  const locale=info.project.use.locale!;const t=labels(locale);
  await backend.start('[mini_codex.compaction]\nasync = false\n');
  await openChat(page,locale);await send(page,'/markdown-stop',locale);
  await expect(page.getByRole('button',{name:t.stopActive,exact:true})).toBeEnabled();
  await page.getByRole('button',{name:t.stopActive,exact:true}).click();
  await expect(page.locator('article').getByRole('status')).toContainText(t.cancelled);
  const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
  const before=await(await request.get(API+'/conversations/'+cid)).json();
  expect(before.runs[0].settings.compaction_async).toBe(false);
  await backend.stop();await backend.start('[mini_codex.compaction]\nasync = true\n');
  await page.reload();await expect(page.locator('article')).toHaveCount(1);
  const after=await(await request.get(API+'/conversations/'+cid)).json();
  expect(after.runs).toEqual(before.runs);expect(after.messages).toEqual(before.messages);
  await page.locator('.run-options summary').click();
  await expect(page.locator('.run-options')).toContainText(t.compactionRequested+': '+t.compactionBlocking);
  await page.getByRole('button',{name:t.newChat,exact:true}).click();
  await send(page,'/markdown-stop',locale);
  await expect(page.getByRole('button',{name:t.stopActive,exact:true})).toBeEnabled();
  await page.getByRole('button',{name:t.stopActive,exact:true}).click();
  await expect(page.locator('article').getByRole('status')).toContainText(t.cancelled);
  await page.locator('.run-options summary').click();
  await expect(page.locator('.run-options')).toContainText(t.compactionRequested+': '+t.compactionBackground);
});

test('DOC-06: cached published document and open panel survive backend process restart',async({page,backend,request},info)=>{
 const locale=info.project.use.locale!;const t=labels(locale);await backend.start();await openChat(page,locale);
 await page.getByRole('button',{name:t.exampleMemo,exact:true}).click();await expect(page.locator('.attachment-list')).toContainText('meeting-notes.txt');
 await page.getByRole('button',{name:t.send,exact:true}).click();await expect(page.locator('.artifact-card')).toHaveCount(1);
 const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
 const before=await(await request.get(API+'/conversations/'+cid)).json();const run=before.runs[0],a=run.artifacts[0];
 const path=API+`/runs/${run.id}/artifacts/${a.id}/download`;const bytes=await(await request.get(path)).body();
 await page.locator('.artifact-card').click();await expect(page.locator('.artifact-panel')).toContainText('12월 3일');
 await backend.stop();await backend.start();await page.reload();
 await expect(page.locator('.artifact-panel')).toContainText('12월 3일');await expect(page.locator('.artifact-card')).toHaveCount(1);
 const after=await(await request.get(API+'/conversations/'+cid)).json();expect(after.runs).toEqual(before.runs);expect(after.messages).toEqual(before.messages);
 expect(await(await request.get(path)).body()).toEqual(bytes);
 await page.keyboard.press('Escape');
});

test('WORK-06: CSV cache survives restart and interrupted fixture tools become incomplete',async({page,backend,request},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);await backend.start();await openChat(page,locale);
 await page.getByRole('button',{name:t.exampleSales,exact:true}).click();await expect(page.locator('.attachment-list')).toContainText('sales.csv');await page.getByRole('button',{name:t.send,exact:true}).click();await expect(page.locator('.artifact-card')).toHaveCount(1);
 const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));const before=await(await request.get(API+'/conversations/'+cid)).json();const run=before.runs[0],a=run.artifacts[0];const path=API+`/runs/${run.id}/artifacts/${a.id}/download`;const bytes=await(await request.get(path)).body();
 await page.locator('.artifact-card').click();await expect(page.locator('.artifact-panel')).toContainText('1500.75');await backend.stop();await backend.start();await page.reload();
 await expect(page.locator('.artifact-panel')).toContainText('1500.75');const after=await(await request.get(API+'/conversations/'+cid)).json();expect(after.runs).toEqual(before.runs);expect(await(await request.get(path)).body()).toEqual(bytes);
 await page.keyboard.press('Escape');await send(page,'/process-slow',locale);await expect(page.locator('article').last().locator('.work-progress li')).toHaveCount(2);
 await backend.stop();await backend.start();await page.reload();await expect(page.locator('article').last().getByRole('status')).toContainText(t.failed);
 const interrupted=await(await request.get(API+'/conversations/'+cid)).json();expect(interrupted.runs[0]).toEqual(run);expect(interrupted.runs[1].events.at(-1).status).toBe('incomplete');expect(interrupted.runs[1].artifacts).toEqual([]);expect(interrupted.runs[1].text).toContain('Preparing');
});


test('CODE-01/02: folder and immutable snapshot survive server restart and local source changes',async({page,backend,request},info)=>{
 const t=labels(info.project.use.locale!);const root=join(backend.config,'..','source');await mkdir(root);await writeFile(join(root,'app.py'),'original bytes\n');await backend.start('',undefined,root);await openChat(page,info.project.use.locale!);await createProject(page,'Persistent workspace',info.project.use.locale!);
 await page.locator('.folder-chip').click();const d=page.getByRole('dialog');await d.getByRole('button',{name:t.chooseFolder+' · Fixture',exact:true}).click();await d.getByRole('button',{name:t.saveFolder,exact:true}).click();await expect(d).toHaveCount(0);
 await page.getByRole('button',{name:t.reviewFiles,exact:true}).click();await d.getByRole('button',{name:t.scanFiles,exact:true}).click();await d.getByRole('button',{name:t.confirmSnapshot,exact:true}).click();await expect(d.locator('.snapshot-result')).toBeVisible();await d.getByRole('button',{name:t.close,exact:true}).last().click();
 const before=await(await request.get(API+'/workspace')).json();const p=before.projects[0];await writeFile(join(root,'app.py'),'changed after capture\n');await backend.stop();await backend.start('',undefined,root);await page.reload();await expect(page.locator('.folder-chip')).toContainText(t.folderConnected);await expect(page.locator('.project-workspace-bar')).toContainText(t.snapshotSaved);
 const after=await(await request.get(API+'/workspace')).json();expect(after.projects[0]).toEqual(p);expect(after.selection).toEqual(before.selection);const snapshots=await(await request.get(API+'/projects/'+p.id+'/snapshots')).json();expect(snapshots).toEqual([p.snapshot]);
});
