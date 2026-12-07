import { test, expect } from '@playwright/test';
import { labels, openChat, send, createProject, chooseProject, openOptions, chooseOptions, fixedLayout } from './helpers';
const API='http://127.0.0.1:8765/api';

test('UX-T01/04: Projects and all Recents share one conversation; expand does not select',async({page,request},info)=>{
  const locale=info.project.use.locale!; const t=labels(locale); const name='UX project '+info.project.name;
  await openChat(page,locale); await createProject(page,name,locale);
  await send(page,'UX stored conversation',locale);
  await expect(page.locator('article').getByRole('status')).toContainText(t.completed);
  const cid=await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'));
  const before=await(await request.get(API+'/workspace')).json();
  const region=page.getByRole('region',{name:t.projects,exact:true}); const recents=page.getByRole('navigation',{name:t.conversations});
  await expect(region.getByRole('button',{name:'UX stored conversation',exact:true})).toHaveCount(1);
  await expect(recents.locator(`button[data-conversation-id="${cid}"]`)).toContainText(name);
  await page.getByRole('button',{name:`${t.toggleProject}: ${name}`,exact:true}).click();
  expect((await(await request.get(API+'/workspace')).json()).selection).toEqual(before.selection);
  await chooseProject(page,null,locale);
  await expect(page.locator('article')).toHaveCount(0);
  await expect(recents.locator(`button[data-conversation-id="${cid}"]`)).toBeVisible();
  await recents.locator(`button[data-conversation-id="${cid}"]`).click();
  await expect(page.locator('article')).toHaveCount(1);
  expect(await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'))).toBe(cid);
  await page.reload(); await expect(page.locator('article')).toHaveCount(1);
  await expect(page.getByRole('button',{name:`▱ ${name}`,exact:true})).toHaveAttribute('aria-pressed','true');
  await fixedLayout(page);
});

test('UX-T02/03/08: modal validation, focus trap, retained name on rejection, one submission',async({page,request},info)=>{
  const locale=info.project.use.locale!; const t=labels(locale); await openChat(page,locale);
  const original=(await(await request.get(API+'/workspace')).json()).projects.length;
  const plus=page.getByRole('button',{name:t.addProject,exact:true});
  await plus.focus(); await plus.press('ArrowDown');
  const item=page.getByRole('menuitem',{name:`▱ ${t.newProject}`,exact:true}); await expect(item).toBeFocused(); await item.press('Enter');
  const dialog=page.getByRole('dialog',{name:t.createProject,exact:true}); const input=dialog.getByRole('textbox',{name:t.projectName,exact:true});
  await expect(input).toBeFocused(); await input.fill('   ');
  await expect(dialog.getByRole('button',{name:t.createProject,exact:true})).toBeDisabled();
  await input.fill('x'.repeat(81)); expect((await input.inputValue()).length).toBe(80);
  for(let n=0;n<8;n++){await page.keyboard.press('Tab'); expect(await dialog.evaluate(el=>el.contains(document.activeElement))).toBe(true);}
  await page.mouse.click(2,2); await expect(dialog).toBeVisible();
  await page.keyboard.press('Escape'); await expect(dialog).toBeHidden(); await expect(plus).toBeFocused();
  expect((await(await request.get(API+'/workspace')).json()).projects.length).toBe(original);
  await plus.click(); await item.click(); await input.fill('Retained project '+info.project.name);
  let calls=0;
  await page.route('**/api/projects',async route=>{
    calls++; if(calls===1) await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({error:'storageFailed'})});
    else {await new Promise(r=>setTimeout(r,250)); await route.continue();}
  });
  await dialog.getByRole('button',{name:t.createProject,exact:true}).click();
  await expect(dialog.getByRole('alert')).toHaveText(t.projectCreateFailed); await expect(input).toHaveValue('Retained project '+info.project.name);
  await dialog.getByRole('button',{name:t.createProject,exact:true}).dblclick(); await expect(dialog).toBeHidden();
  expect(calls).toBe(2);
});

test('UX-T03: lost creation response never retries or guesses by matching name',async({page,request},info)=>{
  const locale=info.project.use.locale!;const t=labels(locale); await openChat(page,locale);
  await page.getByRole('button',{name:t.addProject,exact:true}).click(); await page.getByRole('menuitem',{name:`▱ ${t.newProject}`,exact:true}).click();
  const dialog=page.getByRole('dialog',{name:t.createProject,exact:true}); const name='Lost response '+info.project.name;
  await dialog.getByRole('textbox',{name:t.projectName,exact:true}).fill(name);
  let calls=0;await page.route('**/api/projects',async route=>{calls++;const response=await route.fetch();expect(response.status()).toBe(201);await route.abort();});
  await dialog.getByRole('button',{name:t.createProject,exact:true}).click();
  await expect(dialog.getByRole('alert')).toHaveText(t.projectUncertain);
  await expect(dialog.getByRole('button',{name:t.createProject,exact:true})).toBeDisabled();
  await dialog.getByRole('button',{name:t.refreshProjects,exact:true}).click();
  await expect(dialog.getByRole('alert')).toHaveText(t.projectListRefreshed); expect(calls).toBe(1);
  await dialog.getByRole('button',{name:t.cancel,exact:true}).click();
  expect((await(await request.get(API+'/workspace')).json()).projects.filter((p:{name:string})=>p.name===name)).toHaveLength(1);
  await chooseProject(page,name,locale); await expect(page.locator('header h2')).toHaveText(name);
});

test('UX-T05: draft and pending transitions need explicit discard; navigation does not stop work',async({page,request},info)=>{
  const locale=info.project.use.locale!;const t=labels(locale);await openChat(page,locale);
  await page.locator('textarea').fill('unsent draft');
  await page.getByRole('button',{name:t.newChat,exact:false}).click();
  const confirm=page.getByRole('dialog',{name:t.discardTitle,exact:true});
  await confirm.getByRole('button',{name:t.cancel,exact:true}).click();await expect(page.locator('textarea')).toHaveValue('unsent draft');
  await page.getByRole('button',{name:t.newChat,exact:false}).click();await confirm.getByRole('button',{name:t.discard,exact:true}).click();await expect(page.locator('textarea')).toHaveValue('');
  await page.route('**/runs',route=>route.abort());await send(page,'pending draft',locale);await expect(page.getByRole('alert')).toBeVisible();
  const pending=await page.evaluate(()=>localStorage.getItem('mini-codex-pending'));
  await page.getByRole('button',{name:t.newChat,exact:false}).click();await page.keyboard.press('Escape');
  expect(await page.evaluate(()=>localStorage.getItem('mini-codex-pending'))).toBe(pending);
  await page.getByRole('button',{name:t.newChat,exact:false}).click();await confirm.getByRole('button',{name:t.discard,exact:true}).click();
  await expect.poll(()=>page.evaluate(()=>localStorage.getItem('mini-codex-pending'))).toBeNull();
  await page.unroute('**/runs');await send(page,'/markdown-stop',locale);await expect(page.locator('article pre')).toBeVisible();
  const rid=await page.locator('article').getAttribute('data-run-id');
  await page.getByRole('button',{name:t.newChat,exact:false}).click();
  const run=await(await request.get(API+'/runs/'+rid)).json();expect(run.status).toBe('running');
  await request.post(API+'/runs/'+rid+'/cancel',{data:{}});
});

test('UX-T06/08/09: model submenu Escape, discrete effort/default, speed and bounds',async({page},info)=>{
  const locale=info.project.use.locale!;const t=labels(locale);await openChat(page,locale);
  await chooseOptions(page,locale,{model:'gpt-6.1-sol',effort:'medium',tier:'fast'});
  const popup=await openOptions(page,locale);const slider=popup.getByRole('slider',{name:t.reasoning});
  await expect(slider).toHaveAttribute('aria-valuetext','Medium'); await slider.press('End');await expect(slider).toHaveAttribute('aria-valuetext','Max');
  await slider.press('Home');await expect(slider).toHaveAttribute('aria-valuetext','Low');
  await popup.getByRole('button',{name:t.modelDefault,exact:true}).click();await expect(popup.getByRole('button',{name:t.modelDefault,exact:true})).toHaveAttribute('aria-pressed','true');
  const model=popup.getByRole('button',{name:t.model,exact:true});await model.click();await expect(popup.getByRole('menu')).toBeVisible();
  await page.keyboard.press('Escape');await expect(popup).toBeVisible();await expect(popup.getByRole('menu')).toBeHidden();await expect(model).toBeFocused();
  const box=await popup.boundingBox();expect(box!.x).toBeGreaterThanOrEqual(0);expect(box!.x+box!.width).toBeLessThanOrEqual(page.viewportSize()!.width);
  await page.keyboard.press('Escape');await expect(popup).toBeHidden();await expect(page.getByRole('button',{name:t.executionOptions,exact:true})).toBeFocused();
  await openOptions(page,locale);await page.locator('header').click();await expect(popup).toBeHidden();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);
  const other=locale.startsWith('ko')?'en':'ko'; const otherLabels=labels(other);
  await page.getByRole('combobox',{name:/^(언어|Language)$/}).selectOption(other);
  const translated=await openOptions(page,other);
  await expect(translated.getByRole('button',{name:otherLabels.modelDefault,exact:true})).toHaveAttribute('aria-pressed','true');
  await expect(translated.getByRole('button',{name:`ϟ ${otherLabels.speedFast}`,exact:true})).toHaveAttribute('aria-pressed','true');
  await page.keyboard.press('Escape'); await page.reload();
  await expect(page.getByRole('combobox',{name:/^(언어|Language)$/})).toHaveValue(other);
});
