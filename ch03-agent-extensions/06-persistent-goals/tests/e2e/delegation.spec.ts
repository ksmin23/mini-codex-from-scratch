import {test,expect} from '@playwright/test';
import {labels,openChat,send} from './helpers';
const API='http://127.0.0.1:8765/api';
for(const scenario of ['success','cancel'])test('delegation '+scenario,async({page},info)=>{
 const locale=info.project.use.locale!,t=labels(locale);await openChat(page,locale);
 await page.getByRole('button',{name:t.toolsSkills,exact:true}).click();
 const pop=page.getByRole('dialog',{name:t.toolsSkills,exact:true});
 await pop.getByRole('checkbox',{name:'OpenAI Docs',exact:true}).check();
 await pop.getByRole('checkbox',{name:t.delegationTitle,exact:true}).check();await pop.getByRole('button',{name:t.close,exact:true}).click();
 await send(page,'Compare MCP service-origin HTTP, environment-origin HTTP and stdio. Cite official sources.',locale);
 const card=page.getByRole('region',{name:t.delegationTitle,exact:true});await expect(card).toBeVisible();
 if(scenario==='cancel')await page.getByRole('button',{name:t.stop,exact:true}).click();
 await page.reload();await expect(card).toBeVisible();
 await expect(card.getByRole('status')).toContainText(scenario==='success'?t.delegationPhase_completed:t.delegationPhase_cancelled);
 await card.locator('summary').click();await card.locator('summary').focus();await page.keyboard.press('Enter');await expect(card.locator('details')).not.toHaveAttribute('open','');await page.keyboard.press('Enter');await expect(card).toContainText(t.delegationAppManaged);
 const w=await(await page.request.get(API+'/workspace')).json();const c=await(await page.request.get(API+'/conversations/'+w.selection.conversation_id)).json();const root=c.runs[0];
 expect(w.conversations.some((x:{id:string})=>x.id===root.delegation.child_conversation_id)).toBe(false);
 if(scenario==='success'){
  expect(root.status).toBe('completed');expect(root.session_id).not.toBe(root.delegation.child.session_id);
  await expect(card.getByRole('link',{name:'Official MCP documentation'})).toBeVisible();
 }else{expect(root.status).toBe('cancelled');expect(root.session_id).toBeNull();}
 await card.scrollIntoViewIfNeeded();await page.screenshot({path:`docs/screenshots/readonly-subagents/browser-${info.project.name}-${scenario}.png`});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(page.viewportSize()!.width);
 await expect(page.locator('textarea')).toBeInViewport();await expect(page.getByRole('combobox',{name:/^(언어|Language)$/})).toBeInViewport();
});
