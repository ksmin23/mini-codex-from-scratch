import {test,expect}from '@playwright/test';
import {writeFileSync,readFileSync,renameSync,mkdirSync,rmSync}from 'node:fs';
import {labels,openChat,createProject}from './helpers';
const API='http://127.0.0.1:8765/api';
test('CODE-01/CUX: optional folder creation, menu cancel, snapshot review, no remote run, reload',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);
 await page.getByRole('button',{name:t.addProject,exact:true}).click();await page.getByRole('menuitem',{name:t.newProject,exact:false}).click();
 const dialog=page.getByRole('dialog');await dialog.getByRole('textbox',{name:t.projectName}).fill('Workspace '+info.project.name);await dialog.getByRole('button',{name:t.chooseFolder+' · Fixture',exact:true}).click();await expect(dialog.locator('.folder-path')).toContainText('demo-api');
 await dialog.getByRole('button',{name:t.createProject,exact:true}).click();await expect(dialog).toHaveCount(0);await expect(page.locator('.folder-chip')).toContainText(t.folderConnected);
 await page.locator('textarea').fill('preserved draft');await page.getByRole('button',{name:t.projectFolder+': Workspace '+info.project.name,exact:true}).click();await page.getByRole('menuitem',{name:t.changeFolder,exact:true}).click();await page.keyboard.press('Escape');await expect(page.locator('textarea')).toHaveValue('preserved draft');
 await page.getByRole('button',{name:t.reviewFiles,exact:true}).click();await dialog.getByRole('button',{name:t.scanFiles,exact:true}).click();await expect(dialog.locator('.file-review-list')).toContainText('app.py');
 await expect(dialog.locator('.excluded-file')).toContainText(['.env.local']);expect(await dialog.locator('.excluded-file input:enabled').count()).toBe(0);
 await dialog.getByRole('button',{name:t.confirmSnapshot,exact:true}).click();await expect(dialog.locator('.snapshot-result')).toContainText(t.snapshotSaved);
 await dialog.getByRole('button',{name:t.close,exact:true}).last().click();await page.reload();await expect(page.locator('.project-workspace-bar')).toContainText(t.snapshotSaved);await expect(page.locator('.folder-chip')).toContainText(t.folderConnected);
 const workspace=await(await page.request.get(API+'/workspace')).json();const p=workspace.projects.find((p:{name:string})=>p.name==='Workspace '+info.project.name);const snapshots=await(await page.request.get(API+'/projects/'+p.id+'/snapshots')).json();expect(snapshots).toHaveLength(1);expect(snapshots[0].entries.some((e:{path:string})=>e.path==='.env.local')).toBe(false);expect(workspace.conversations.filter((c:{project_id:string})=>c.project_id===p.id)).toHaveLength(0);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);
});

test('CODE-02/CUX: stale file rejects confirmation; disconnect preserves snapshot and source',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const name='Stale '+info.project.name;await createProject(page,name,info.project.use.locale!);
 await page.locator('.folder-chip').click();const dialog=page.getByRole('dialog');await dialog.getByRole('button',{name:t.chooseFolder+' · Fixture',exact:true}).click();await dialog.getByRole('button',{name:t.saveFolder,exact:true}).click();await expect(dialog).toHaveCount(0);
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;const original=readFileSync(root+'/app.py');
 await page.getByRole('button',{name:t.reviewFiles,exact:true}).click();await dialog.getByRole('button',{name:t.scanFiles,exact:true}).click();await expect(dialog.locator('.file-review-list')).toBeVisible();writeFileSync(root+'/app.py',Buffer.concat([original,Buffer.from('# changed\n')]));
 await dialog.getByRole('button',{name:t.confirmSnapshot,exact:true}).click();await expect(dialog.getByRole('alert')).toHaveText(t.snapshotChanged);await dialog.getByRole('button',{name:t.scanFiles,exact:true}).click();await dialog.getByRole('button',{name:t.confirmSnapshot,exact:true}).click();await expect(dialog.locator('.snapshot-result')).toBeVisible();await dialog.getByRole('button',{name:t.close,exact:true}).last().click();
 await page.locator('.folder-chip').click();await dialog.getByRole('button',{name:t.disconnectFolder,exact:true}).click();await expect(dialog).toContainText(t.disconnectConfirm);await dialog.getByRole('button',{name:t.disconnectFolder,exact:true}).click();await expect(dialog).toHaveCount(0);await expect(page.locator('.folder-chip')).toContainText(t.folderDisconnected);await expect(page.getByRole('button',{name:t.reviewFiles,exact:true})).toBeDisabled();await expect(page.locator('.project-workspace-bar')).toContainText(t.previousFolderSnapshot);
 expect(readFileSync(root+'/app.py').length).toBeGreaterThan(original.length);writeFileSync(root+'/app.py',original);
});

test('CUX: folder save reply loss is checked, not resubmitted',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);await createProject(page,'Unknown '+info.project.name,info.project.use.locale!);await page.locator('.folder-chip').click();const d=page.getByRole('dialog');await d.getByRole('button',{name:t.chooseFolder+' · Fixture',exact:true}).click();let calls=0;
 await page.route('**/api/projects/*/folder',async route=>{calls++;await route.fetch();await route.abort('failed');});await d.getByRole('button',{name:t.saveFolder,exact:true}).click();await expect(d.getByRole('alert')).toHaveText(t.folderSaveUnknown);expect(calls).toBe(1);await expect(d.getByRole('button',{name:t.saveFolder,exact:true})).toBeDisabled();await d.getByRole('button',{name:t.checkFolderAgain,exact:true}).click();await expect(d).toHaveCount(0);await expect(page.locator('.folder-chip')).toContainText(t.folderConnected);expect(calls).toBe(1);
});

test('CODE-02/CUX: selected subset and lost snapshot reply recover a single saved snapshot',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);const name='Snapshot unknown '+info.project.name;await createProject(page,name,info.project.use.locale!);await page.locator('.folder-chip').click();const d=page.getByRole('dialog');await d.getByRole('button',{name:t.chooseFolder+' · Fixture',exact:true}).click();await d.getByRole('button',{name:t.saveFolder,exact:true}).click();await expect(d).toHaveCount(0);
 await page.getByRole('button',{name:t.reviewFiles,exact:true}).click();await d.getByRole('button',{name:t.scanFiles,exact:true}).click();await d.locator('.file-review-list label').filter({hasText:'README.md'}).locator('input').uncheck();let calls=0;
 await page.route('**/api/projects/*/snapshots',async route=>{if(route.request().method()==='POST'){calls++;await route.fetch();await route.abort('failed');}else await route.continue();});await d.getByRole('button',{name:t.confirmSnapshot,exact:true}).click();await expect(d.getByRole('alert')).toHaveText(t.snapshotSaveUnknown);expect(calls).toBe(1);await expect(d.getByRole('button',{name:t.confirmSnapshot,exact:true})).toBeDisabled();await d.getByRole('button',{name:t.checkSnapshot,exact:true}).click();await expect(d.locator('.snapshot-result')).toBeVisible();expect(calls).toBe(1);
 const w=await(await page.request.get(API+'/workspace')).json();const p=w.projects.find((p:{name:string})=>p.name===name);const rows=await(await page.request.get(API+'/projects/'+p.id+'/snapshots')).json();expect(rows).toHaveLength(1);expect(rows[0].entries.some((e:{path:string})=>e.path==='README.md')).toBe(false);
});

test('CUX review fixes: cancel pending scan and handle invalid ignore rules without a snapshot',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);await createProject(page,'Cancel scan '+info.project.name,info.project.use.locale!);await page.locator('.folder-chip').click();const d=page.getByRole('dialog');await d.getByRole('button',{name:t.chooseFolder+' · Fixture',exact:true}).click();await d.getByRole('button',{name:t.saveFolder,exact:true}).click();await expect(d).toHaveCount(0);await page.locator('textarea').fill('draft survives scan cancel');let snapshotPosts=0;
 page.on('request',r=>{if(r.method()==='POST'&&r.url().endsWith('/snapshots'))snapshotPosts++;});
 for(const action of ['escape','cancel']){
  let release!:()=>void,entered!:()=>void,finished!:()=>void;const gate=new Promise<void>(resolve=>release=resolve);const ready=new Promise<void>(resolve=>entered=resolve);const done=new Promise<void>(resolve=>finished=resolve);
  await page.route('**/api/projects/*/review',async route=>{const response=await route.fetch();entered();await gate;try{await route.fulfill({response});}catch{/* The cancelled fetch no longer has a consumer. */}finally{finished();}});
  await page.getByRole('button',{name:t.reviewFiles,exact:true}).click();await d.getByRole('button',{name:t.scanFiles,exact:true}).click();await ready;await expect(d.getByRole('button',{name:t.scanningFiles,exact:true})).toBeDisabled();
  if(action==='escape')await page.keyboard.press('Escape');else await d.getByRole('button',{name:t.cancel,exact:true}).click();await expect(d).toHaveCount(0);release();await done;await page.unroute('**/api/projects/*/review');await expect(d).toHaveCount(0);await expect(page.locator('textarea')).toHaveValue('draft survives scan cancel');
 }
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;const original=readFileSync(root+'/.gitignore');
 try{writeFileSync(root+'/.gitignore','!\n');await page.getByRole('button',{name:t.reviewFiles,exact:true}).click();await d.getByRole('button',{name:t.scanFiles,exact:true}).click();await expect(d.getByRole('alert')).toHaveText(t.ignoreRulesInvalid);expect(snapshotPosts).toBe(0);await expect(d.locator('.file-review-list')).toHaveCount(0);await d.getByRole('button',{name:t.cancel,exact:true}).click();await expect(page.locator('textarea')).toHaveValue('draft survives scan cancel');}finally{writeFileSync(root+'/.gitignore',original);}
});


test('CUX reconnect: replaced folder at the same path can save a new connection',async({page},info)=>{
 const t=labels(info.project.use.locale!);await openChat(page,info.project.use.locale!);await createProject(page,'Replaced folder '+info.project.name,info.project.use.locale!);await page.locator('.folder-chip').click();const d=page.getByRole('dialog');await d.getByRole('button',{name:t.chooseFolder+' · Fixture',exact:true}).click();await d.getByRole('button',{name:t.saveFolder,exact:true}).click();await expect(d).toHaveCount(0);
 const root=(await(await page.request.get(API+'/workspace/fixture-folder')).json()).path;const w=await(await page.request.get(API+'/workspace')).json();const p=w.projects.find((p:{name:string})=>p.name==='Replaced folder '+info.project.name);
 renameSync(root,root+'-reconnect-original');mkdirSync(root);writeFileSync(root+'/new.py','replacement folder\n');
 try{await page.reload();await expect(page.locator('.folder-chip')).toContainText(t.folderUnavailable);await page.locator('.folder-chip').click();await expect(d.getByRole('button',{name:t.saveFolder,exact:true})).toBeEnabled();await d.getByRole('button',{name:t.saveFolder,exact:true}).click();await expect(d).toHaveCount(0);await expect(page.locator('.folder-chip')).toContainText(t.folderConnected);const after=await(await page.request.get(API+'/workspace')).json();const saved=after.projects.find((q:{id:string})=>q.id===p.id);expect(saved.folder.id).not.toBe(p.folder.id);expect(saved.folder_revision).toBe(p.folder_revision+1);}finally{rmSync(root,{recursive:true});renameSync(root+'-reconnect-original',root);}
});
