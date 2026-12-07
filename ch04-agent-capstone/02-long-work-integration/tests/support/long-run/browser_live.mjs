// Exactly three fresh Run inputs and one Steering message in a synthetic proof.
import {chromium,expect} from '@playwright/test';
import {existsSync,mkdirSync,readFileSync,writeFileSync,realpathSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
const [home,out]=process.argv.slice(2),API='http://127.0.0.1:8765/api';if(!home||!out||existsSync(out))throw Error('fresh explicit proof/output required');
const plan=JSON.parse(readFileSync(join(home,'plan.json'),'utf8'));const get=async()=>await(await fetch(API+'/conversations/'+plan.conversation_id)).json();
async function guard(index){const data=await get(),workspace=await(await fetch(API+'/workspace')).json();const project=workspace.projects.find(p=>p.id===plan.project_id);
if(data.id!==plan.conversation_id||data.project_id!==plan.project_id||data.runs.length!==index||project?.folder?.path!==realpathSync(join(home,'source'))||project.snapshot?.id!==plan.snapshot_id)throw Error('proof target mismatch');
for(const entry of plan.manifest){const raw=readFileSync(join(home,'source',entry.path));if(createHash('sha256').update(raw).digest('hex')!==entry.sha256)throw Error('source changed');}}
await guard(0);mkdirSync(out);const browser=await chromium.launch();const results=[];
try{const page=await browser.newPage({viewport:{width:1160,height:760}});await page.addInitScript(plan=>{localStorage.setItem('mini-codex-conversation',plan.conversation_id);localStorage.setItem('mini-codex-language','en');},plan);
for(let stage=0;stage<3;stage++){
 await page.goto('http://127.0.0.1:1420');await page.getByRole('checkbox',{name:'Use saved snapshot for next run',exact:false}).check();await expect(page.getByRole('checkbox',{name:'Use saved snapshot for next run',exact:false})).toHaveAccessibleName(new RegExp(plan.snapshot_id.slice(0,8)));
 await guard(stage);const deadline=Date.now()+600000;const remaining=()=>{const n=deadline-Date.now();if(n<=0)throw Error('Run observation deadline exceeded; inspect remote identity before retry');return n;};if(await page.evaluate(()=>localStorage.getItem('mini-codex-conversation'))!==plan.conversation_id)throw Error('wrong UI conversation');
 await page.locator('textarea').fill(plan.prompts[stage]);const submitted_at=new Date().toISOString();await page.getByRole('button',{name:'Send',exact:true}).click();
 await expect.poll(async()=>(await get()).runs.length).toBe(stage+1);
 if(stage===1){await expect.poll(async()=>!!(await get()).runs.at(-1).turn_id,{timeout:remaining(),intervals:[1000]}).toBe(true);
 await page.locator('textarea').fill(plan.steering);await expect(page.getByRole('button',{name:'Send instruction',exact:true})).toBeEnabled({timeout:15000});await page.getByRole('button',{name:'Send instruction',exact:true}).click();await expect(page.locator('.steering-message')).toContainText('API accepted');await page.screenshot({path:join(out,'02-browser-load-steering-en.png')});await page.reload();}
 await expect.poll(async()=>{const r=(await get()).runs.at(-1);if(['failed','cancelled','unknown'].includes(r.status))throw Error(JSON.stringify({id:r.id,status:r.status,error:r.error}));return r.status==='completed'&&r.snapshot_verification==='verified';},{timeout:remaining(),intervals:[1000]}).toBe(true);
 const run=(await get()).runs.at(-1);results.push({stage:stage+1,submitted_at,verified_observed_at:new Date().toISOString(),run});
 await page.locator('.run-options').last().scrollIntoViewIfNeeded();await page.screenshot({path:join(out,`${stage+1}1-browser-complete-en.png`)});
 writeFileSync(join(out,'browser-results.json'),JSON.stringify({results},null,2));
}
console.log('Three browser hosted Runs completed and source measurements verified; one Steering input; evidence saved.');
}finally{await browser.close();}
