import {test,expect} from '@playwright/test';
import {labels,openChat} from './helpers';
const API='http://127.0.0.1:8765/api';
const words=(locale:string)=>locale==='ko'?{tools:'도구 및 스킬',locked:'전송·실행·상태 대조 중',progress:'작업 과정'}:{tools:'Tools & Skills',locked:'Selection is locked',progress:'Work progress'};
async function create(page:any){const c=await(await page.request.post(API+'/conversations',{data:{}})).json();await page.request.post(API+'/selection',{data:{project_id:null,conversation_id:c.id}});await page.reload();return c.id;}
for(const fail of [false,true])test('MCP selection, actual item, reload, error and optout '+fail,async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale),w=words(locale);await openChat(page,locale);const cid=await create(page);
 await page.getByRole('button',{name:w.tools,exact:true}).click();await page.getByRole('checkbox',{name:'OpenAI Docs'}).check();await page.keyboard.press('Escape');
 await expect(page.getByRole('button',{name:new RegExp(w.tools)})).toBeFocused();
 await page.reload();await page.getByRole('button',{name:new RegExp(w.tools)}).click();await expect(page.getByRole('checkbox',{name:'OpenAI Docs'})).toBeChecked();await page.keyboard.press('Escape');
 await page.locator('textarea').fill(fail?'/mcp-error':'Compare MCP connection origins');await page.getByRole('button',{name:t.send,exact:true}).click();
 await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+cid)).json()).runs[0]?.status).toBe(fail?'failed':'completed');
 await page.reload();await page.locator('.work-progress > summary').click();
 if(fail)await expect(page.getByRole('alert').filter({hasText:'Connection failed (fixture)'})).toBeVisible();
 else await expect(page.locator('.work-progress nav a')).toHaveCount(1);
 const c=await(await page.request.get(API+'/conversations/'+cid)).json();expect(c.runs).toHaveLength(1);expect(c.runs[0].events).toHaveLength(1);
 await page.screenshot({path:info.outputPath(fail?'mcp-error.png':'mcp-result.png')});
 await page.getByRole('button',{name:new RegExp(w.tools)}).click();await page.getByRole('checkbox',{name:'OpenAI Docs'}).uncheck();await page.keyboard.press('Escape');
 await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+cid)).json()).mcp_selection).toEqual([]);
 await create(page);await page.getByRole('button',{name:w.tools,exact:true}).click();await expect(page.getByRole('checkbox',{name:'OpenAI Docs'})).not.toBeChecked();
});
test('MCP pending selection locked, stop and reconnect without new input',async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale),w=words(locale);await openChat(page,locale);const cid=await create(page);
 await page.getByRole('button',{name:w.tools,exact:true}).click();await page.getByRole('checkbox',{name:'OpenAI Docs'}).check();await page.keyboard.press('Escape');
 await page.locator('textarea').fill('Search docs');await page.getByRole('button',{name:t.send,exact:true}).click();
 await page.getByRole('button',{name:new RegExp(w.tools)}).click();await expect(page.getByRole('checkbox',{name:'OpenAI Docs'})).toBeDisabled();await page.keyboard.press('Escape');
 await page.getByRole('button',{name:t.stop,exact:true}).click();await page.reload();
 await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+cid)).json()).runs[0]?.status).toBe('cancelled');
 expect((await(await page.request.get(API+'/conversations/'+cid)).json()).runs).toHaveLength(1);
});

test('MCP selection failure restores choice and preserves draft',async({page},info)=>{
 const locale=info.project.use.locale!,w=words(locale);await openChat(page,locale);await create(page);
 await page.locator('textarea').fill('Keep this draft');await page.route('**/api/conversations/*/mcp',route=>route.fulfill({status:409,contentType:'application/json',body:JSON.stringify({error:'mcpUnavailable'})}));
 await page.getByRole('button',{name:w.tools,exact:true}).click();await page.getByRole('checkbox',{name:'OpenAI Docs'}).click();
 await expect(page.getByRole('checkbox',{name:'OpenAI Docs'})).not.toBeChecked();await expect(page.locator('textarea')).toHaveValue('Keep this draft');
});
test('MCP empty result is visible without invented sources',async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale),w=words(locale);await openChat(page,locale);const cid=await create(page);
 await page.getByRole('button',{name:w.tools,exact:true}).click();await page.getByRole('checkbox',{name:'OpenAI Docs'}).check();await page.keyboard.press('Escape');
 await page.locator('textarea').fill('/mcp-empty');await page.getByRole('button',{name:t.send,exact:true}).click();
 await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+cid)).json()).runs[0]?.status).toBe('completed');
 await page.locator('.work-progress > summary').click();await expect(page.getByText(t.mcpEmptyResult,{exact:true})).toBeVisible();await expect(page.locator('.work-progress nav a')).toHaveCount(0);
});
test('MCP delayed POST cannot overwrite a newer selection from another window',async({page},info)=>{
 const locale=info.project.use.locale!,w=words(locale);await openChat(page,locale);const cid=await create(page);
 let release!:()=>void;const held=new Promise<void>(resolve=>{release=resolve;});let ready!:()=>void;const saved=new Promise<void>(resolve=>{ready=resolve;});
 await page.route('**/api/conversations/'+cid+'/mcp',async route=>{const response=await route.fetch();const body=await response.json();ready();await held;await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)});});
 await page.getByRole('button',{name:w.tools,exact:true}).click();await page.getByRole('checkbox',{name:'OpenAI Docs'}).check();await saved;
 const latest=await page.request.post(API+'/conversations/'+cid+'/mcp',{data:{ids:[]}});expect(latest.ok()).toBe(true);
 // Observe the newer SSE state before releasing the older HTTP response.
 await expect(page.getByRole('checkbox',{name:'OpenAI Docs',exact:true})).toBeDisabled();await page.waitForTimeout(1200);release();
 await expect(page.getByRole('checkbox',{name:'OpenAI Docs'})).toBeEnabled();await expect(page.getByRole('checkbox',{name:'OpenAI Docs'})).not.toBeChecked();
 await page.reload();await page.getByRole('button',{name:w.tools,exact:true}).click();await expect(page.getByRole('checkbox',{name:'OpenAI Docs'})).not.toBeChecked();
});
test('MCP popover close remains readable in the app dark theme',async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale),w=words(locale);await openChat(page,locale);await create(page);
 await page.getByRole('button',{name:w.tools,exact:true}).click();
 const close=page.getByRole('dialog',{name:w.tools}).getByRole('button',{name:t.close,exact:true});
 const contrast=await close.evaluate(el=>{
  const style=getComputedStyle(el);const luminance=(color:string)=>{const rgb=color.match(/[\d.]+/g)!.slice(0,3).map(Number).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;};
  const fg=luminance(style.color),bg=luminance(style.backgroundColor);return(Math.max(fg,bg)+.05)/(Math.min(fg,bg)+.05);
 });expect(contrast).toBeGreaterThanOrEqual(4.5);
 await page.screenshot({path:info.outputPath('mcp-popover-contrast.png')});await close.click();await expect(page.getByRole('button',{name:w.tools,exact:true})).toBeFocused();
});
