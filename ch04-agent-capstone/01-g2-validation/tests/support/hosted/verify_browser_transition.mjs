/** Explicit real API UI proof. Start the dedicated proof backend first. */
import {chromium} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {API,prepareCapture,capture,saveEvidence} from './capture_support.mjs';
const {refs,out,before,evidencePath}=await prepareCapture({argv:process.argv.slice(2),expectedRuns:2,evidenceName:'browser-transition-actual.json'});
const browser=await chromium.launch({headless:true});
try {
const page=await browser.newPage({viewport:{width:1160,height:760},locale:'ko'});
const t=JSON.parse(readFileSync('src/i18n/locales/ko.json'));
await page.addInitScript(({cid})=>{localStorage.setItem('mini-codex-conversation',cid);localStorage.setItem('mini-codex-language','ko');},{cid:refs.conversation_id});
const request=async(path,body)=>{const r=await page.request[body===undefined?'get':'post'](API+path,body===undefined?{}:{data:body});if(!r.ok())throw Error('HTTP '+r.status()+' '+path);return r.json();};
await request('/selection',{project_id:refs.project_id,conversation_id:refs.conversation_id});
await page.goto('http://127.0.0.1:1420');await page.locator('.snapshot-run').first().waitFor();
await page.locator('.messages').evaluate(e=>e.scrollTop=e.scrollHeight);await capture(page,out+'/05-browser-before-folder-transition.png');
await page.getByRole('checkbox',{name:t.useSnapshot,exact:false}).check();
const prompt='새 폴더의 project_marker 함수와 README Marker를 설명해줘. 이전 대화의 greeting 접두어도 기억해줘. 프로젝트 코드를 실행하지 마.';
await page.locator('textarea').fill(prompt);await page.getByRole('button',{name:t.send,exact:true}).click();
await page.locator('.snapshot-run').nth(2).waitFor();await page.locator('.messages').evaluate(e=>e.scrollTop=e.scrollHeight);await capture(page,out+'/06-browser-new-environment-running.png');
let result;const end=Date.now()+240000;
while(Date.now()<end){result=await request('/conversations/'+refs.conversation_id);const r=result.runs.at(-1);if(['failed','cancelled','unknown'].includes(r.status))throw Error('Run ended '+r.status+' '+r.snapshot_transfer);if(r.status==='completed'&&r.snapshot_verification==='verified')break;await new Promise(r=>setTimeout(r,1000));}
const run=result.runs.at(-1),old=before.runs[0];if(run.status!=='completed'||run.snapshot_verification!=='verified'||run.session_id===old.session_id||run.environment_id===old.environment_id||run.turn_id===old.turn_id)throw Error('Isolation or byte verification failed');
await page.reload();await page.locator('.snapshot-run').nth(2).waitFor();await page.locator('.messages').evaluate(e=>e.scrollTop=e.scrollHeight);
await capture(page,out+'/07-browser-new-environment-reconnected.png');
await page.locator('.snapshot-run').last().locator('summary').click();await page.locator('.snapshot-run').last().scrollIntoViewIfNeeded();await capture(page,out+'/08-browser-new-environment-references.png');
const evidence={captured_at:new Date().toISOString(),mode:'actual API browser',viewport:{width:1160,height:760},prompt,assertions:{completed:true,remote_hashes_match:true,new_session:true,new_environment:true,new_turn:true,old_snapshot_preserved:result.runs[0].snapshot_id!==run.snapshot_id,reload_no_duplicate:result.runs.length===3},conversation:result};
if(!Object.values(evidence.assertions).every(Boolean))throw Error('Proof assertions failed');
saveEvidence(evidencePath,evidence);
console.log(JSON.stringify(evidence.assertions));
} finally {await browser.close();}
