import {test,expect} from '@playwright/test';
import {labels,openChat} from './helpers';
const API='http://127.0.0.1:8765/api';
for(const stop of [false,true])test('Skill select, fixed binding, stop and reload '+stop,async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);const tools=locale==='ko'?'도구 및 스킬':'Tools & Skills';await openChat(page,locale);
 const c=await(await page.request.post(API+'/conversations',{data:{}})).json();await page.request.post(API+'/selection',{data:{project_id:null,conversation_id:c.id}});await page.reload();
 await page.getByRole('button',{name:tools,exact:true}).click();await page.getByRole('checkbox',{name:'docs-research',exact:true}).click();
 await expect(page.getByRole('alert')).toBeVisible();await expect(page.getByRole('checkbox',{name:'docs-research',exact:true})).not.toBeChecked();
 await page.getByRole('checkbox',{name:'OpenAI Docs',exact:true}).check();await page.getByRole('checkbox',{name:'docs-research',exact:true}).check();
 await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+c.id)).json()).skill_selection?.id).toBe('docs-research');await expect(page.getByRole('checkbox',{name:'OpenAI Docs',exact:true})).toBeDisabled();await page.keyboard.press('Escape');await page.reload();
 await page.getByRole('button',{name:new RegExp(tools)}).click();await expect(page.getByRole('checkbox',{name:'docs-research',exact:true})).toBeChecked();await page.screenshot({path:info.outputPath('skills-selection.png')});await page.keyboard.press('Escape');
 await page.locator('textarea').fill('Use docs-research to compare MCP service and environment.');await page.getByRole('button',{name:t.send,exact:true}).click();
 if(stop){await expect(page.getByRole('button',{name:t.stopActive,exact:true})).toBeVisible();await page.getByRole('button',{name:t.stopActive,exact:true}).click();}
 await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+c.id)).json()).runs[0]?.status).toBe(stop?'cancelled':'completed');
 await page.reload();await expect(page.locator('.skill-run')).toBeVisible();const latest=await(await page.request.get(API+'/conversations/'+c.id)).json();expect(latest.runs).toHaveLength(1);expect(latest.runs[0].skill.bundle_hash).toBe(latest.skill_selection.bundle_hash);expect(latest.runs[0].artifact_state).toBe('not_requested');
 await page.getByRole('button',{name:new RegExp(tools)}).click();await expect(page.getByRole('checkbox',{name:'docs-research',exact:true})).toBeDisabled();await page.keyboard.press('Escape');
 if(!stop){await page.locator('textarea').fill('Keep the same report structure.');await page.getByRole('button',{name:t.send,exact:true}).click();await expect.poll(async()=>(await(await page.request.get(API+'/conversations/'+c.id)).json()).runs.at(-1)?.status).toBe('completed');}
 await page.screenshot({path:info.outputPath(stop?'skills-cancel.png':'skills-result.png')});
});
