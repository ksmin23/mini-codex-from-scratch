import { test,expect } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { openChat,send,labels } from './helpers';
const API='http://127.0.0.1:8765/api';
const memo=readFileSync('examples/meeting-notes/meeting-notes.txt');

test('DOC-01/02: pending removal blocks send and other attachment mutations',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);
 await page.locator('input[type=file]').setInputFiles([{name:'first.txt',mimeType:'text/plain',buffer:memo},{name:'second.txt',mimeType:'text/plain',buffer:memo}]);
 await expect(page.locator('.attachment-list li')).toHaveCount(2);await page.locator('textarea').fill('파일 검토');
 let release!:()=>void;const gate=new Promise<void>(resolve=>release=resolve);
 let captured!:()=>void;const started=new Promise<void>(resolve=>captured=resolve);
 await page.route('**/api/attachments/*/remove',async route=>{captured();await gate;await route.continue();},{times:1});
 await page.getByRole('button',{name:t.removeAttachment+': first.txt',exact:true}).click();await started;
 await expect(page.getByRole('button',{name:t.send,exact:true})).toBeDisabled();
 await expect(page.getByRole('button',{name:t.removeAttachment+': second.txt',exact:true})).toBeDisabled();
 await expect(page.locator('button').and(page.getByRole('button',{name:t.attachFile,exact:true}))).toBeDisabled();
 await expect(page.getByRole('button',{name:t.newChat,exact:true})).toBeDisabled();
 release();await expect(page.locator('.attachment-list li')).toHaveCount(1);
 await expect(page.locator('.attachment-list')).toContainText('second.txt');
 await page.getByRole('button',{name:t.removeAttachment+': second.txt',exact:true}).click();await expect(page.locator('.attachment-list')).toHaveCount(0);
});

test('DOC-01/05/06: local attachment, exact preview/download, language change and panel recovery',async({page},info)=>{
 const locale=info.project.use.locale!;const t=labels(locale);
 await openChat(page,locale);
 await page.locator('input[type=file]').setInputFiles({name:'meeting-notes.txt',mimeType:'text/plain',buffer:memo});
 await expect(page.locator('.attachment-list')).toContainText('meeting-notes.txt');
 await page.getByRole('button',{name:t.removeAttachment+': meeting-notes.txt',exact:true}).click();
 await expect(page.locator('.attachment-list')).toHaveCount(0);
 await page.getByRole('button',{name:t.exampleMemo,exact:true}).click();
 await expect(page.locator('.attachment-list')).toContainText('meeting-notes.txt');
 await expect(page.locator('textarea')).toHaveValue(t.documentPrompt);
 await page.getByRole('button',{name:t.send,exact:true}).click();
 await expect(page.locator('.artifact-card')).toHaveCount(1);
 await expect(page.locator('.attachment-list')).toHaveCount(0);
 const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
 const snapshot=await(await page.request.get(API+'/conversations/'+cid)).json();
 const run=snapshot.runs[0],artifact=run.artifacts[0];
 expect(run.environment_type).toBe('openai_hosted');expect(run.attachments[0].name).toBe('meeting-notes.txt');
 await page.locator('.artifact-card').click();
 const panel=page.locator('.artifact-panel');await expect(panel).toContainText('12월 3일');
 await expect(panel).toContainText('지민');await expect(panel).toContainText('민수');
 const preview=await(await page.request.get(API+`/runs/${run.id}/artifacts/${artifact.id}`)).json();
 const pending=page.waitForEvent('download');await panel.getByRole('button',{name:t.downloadDocument,exact:true}).click();
 const download=await pending;expect(download.suggestedFilename()).toBe('team-email.md');
 expect(readFileSync((await download.path())!).toString()).toBe(preview.text);
 await page.reload();await expect(page.locator('.artifact-panel')).toContainText('12월 3일');
 await expect(page.locator('.artifact-card')).toHaveCount(1);
 await page.keyboard.press('Escape');await expect(panel).toHaveCount(0);
 await page.getByRole('combobox',{name:/^(언어|Language)$/}).selectOption(locale.startsWith('ko')?'en':'ko');
 await page.locator('.artifact-card').click();await expect(panel).toContainText('12월 3일');
 // A second version has its own Run/Turn/cache while the first bytes remain unchanged.
 await page.keyboard.press('Escape');
 await send(page,'새 버전의 이메일을 만들어줘.',locale.startsWith('ko')?'en':'ko');
 await expect(page.locator('.artifact-card')).toHaveCount(2);
 const after=await(await page.request.get(API+'/conversations/'+cid)).json();
 expect(after.runs[1].artifacts[0].id).not.toBe(artifact.id);
 expect((await(await page.request.get(API+`/runs/${run.id}/artifacts/${artifact.id}`)).json()).text).toBe(preview.text);
 // A late download error belongs to the old document, even after another card opens.
 const currentT=labels(locale.startsWith('ko')?'en':'ko');
 await page.locator('.artifact-card').first().click();await expect(panel).toContainText(run.id);
 let failDownload!:()=>void;const gate=new Promise<void>(resolve=>failDownload=resolve);
 let captured!:()=>void;const started=new Promise<void>(resolve=>captured=resolve);
 const url=API+`/runs/${run.id}/artifacts/${artifact.id}/download`;
 await page.route(url,async route=>{captured();await gate;await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({error:'artifactUnavailable'})});},{times:1});
 await panel.getByRole('button',{name:currentT.downloadDocument,exact:true}).click();await started;
 if(page.viewportSize()!.width<=900)await page.keyboard.press('Escape');
 await page.locator('.artifact-card').last().click();await expect(panel).toContainText(after.runs[1].id);
 const finished=page.waitForResponse(url);failDownload();await(await finished).finished();
 await page.evaluate(()=>new Promise<void>(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
 await expect(panel.getByRole('alert')).toHaveCount(0);
});

test('DOC-02/07: lost reply creates one document; in-flight instruction changes the fixture file',async({page},info)=>{
 const locale=info.project.use.locale!;const t=labels(locale);await openChat(page,locale);
 await page.getByRole('button',{name:t.exampleMemo,exact:true}).click();
 await expect(page.locator('.attachment-list')).toContainText('meeting-notes.txt');
 let lost=false;
 await page.route('**/api/conversations/*/runs',async route=>{if(!lost){lost=true;await route.fetch();await route.abort('failed');}else await route.continue();});
 await page.locator('textarea').fill('/document-slow');await page.getByRole('button',{name:t.send,exact:true}).click();
 await expect(page.getByRole('button',{name:t.stopActive,exact:true})).toBeEnabled();
 await page.locator('textarea').fill('경영진에게 격식 있는 이메일로 작성해줘.');
 await expect(page.getByRole('button',{name:t.steerSend,exact:true})).toBeEnabled();
 await page.getByRole('button',{name:t.steerSend,exact:true}).click();
 await expect(page.locator('.steering-message')).toContainText(t.delivery_accepted);
 await expect(page.locator('.artifact-card')).toHaveCount(1,{timeout:25000});
 await page.locator('.artifact-card').click();await expect(page.locator('.artifact-panel')).toContainText('경영진');
 const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
 const snap=await(await page.request.get(API+'/conversations/'+cid)).json();
 expect(snap.runs).toHaveLength(1);expect(snap.messages.filter((m:{intent:string})=>m.intent==='steering')).toHaveLength(1);
});

test('DOC-01/04/06: invalid input and cancelled generation do not expose an old artifact',async({page},info)=>{
 const locale=info.project.use.locale!;const t=labels(locale);await openChat(page,locale);
 await page.locator('input[type=file]').setInputFiles({name:'bad.pdf',mimeType:'application/pdf',buffer:Buffer.from('bad')});
 await expect(page.getByRole('alert')).toContainText(t.invalidAttachment);
 await page.getByRole('button',{name:t.exampleMemo,exact:true}).click();
 await expect(page.locator('.attachment-list')).toContainText('meeting-notes.txt');
 await send(page,'/document-slow',locale);await expect(page.getByRole('button',{name:t.stopActive,exact:true})).toBeEnabled();
 await page.getByRole('button',{name:t.stopActive,exact:true}).click();
 await expect(page.locator('article').getByRole('status')).toContainText(t.cancelled);
 await expect(page.locator('.artifact-card')).toHaveCount(0);
 await page.reload();await expect(page.locator('.artifact-card')).toHaveCount(0);
 const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
 const snap=await(await page.request.get(API+'/conversations/'+cid)).json();
 expect((await page.request.post(API+'/runs/'+snap.runs[0].id+'/artifacts/refresh',{data:{}})).status()).toBe(409);
});

test('DOC-04: missing artifact is separate from completion and retrieval retry never resends input',async({page},info)=>{
 const locale=info.project.use.locale!;const t=labels(locale);await openChat(page,locale);
 await page.getByRole('button',{name:t.exampleMemo,exact:true}).click();await expect(page.locator('.attachment-list')).toContainText('meeting-notes.txt');
 await send(page,'/document-missing',locale);await expect(page.locator('article').getByRole('status')).toContainText(t.completed);
 await expect(page.getByRole('alert')).toContainText(t.artifactMissing);await expect(page.locator('.artifact-card')).toHaveCount(0);
 await page.getByRole('button',{name:t.retryArtifacts,exact:true}).click();await expect(page.getByRole('alert')).toContainText(t.artifactMissing);
 const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
 const snap=await(await page.request.get(API+'/conversations/'+cid)).json();expect(snap.runs).toHaveLength(1);expect(snap.runs[0].status).toBe('completed');
});
