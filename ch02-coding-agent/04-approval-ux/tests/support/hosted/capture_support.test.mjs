import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,existsSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {spawnSync} from 'node:child_process';
import {prepareCapture,capture,saveEvidence} from './capture_support.mjs';
function fixture(t){const home=mkdtempSync(join(tmpdir(),'mini-proof-guard-'));t.after(()=>rmSync(home,{recursive:true,force:true}));writeFileSync(join(home,'refs.json'),JSON.stringify({conversation_id:'synthetic'}));return home;}
test('Both real capture CLIs reject existing evidence before browser/API access',t=>{
 const home=fixture(t),out=join(home,'saved');mkdirSync(out);const png=join(out,'01-browser-initial-verified.png');writeFileSync(png,'original');
 for(const script of ['verify_browser.mjs','verify_browser_transition.mjs']){
  const child=spawnSync(process.execPath,[resolve('tests/support/hosted',script),'--home',home,'--out',out],{encoding:'utf8',timeout:10000});
  assert.notEqual(child.status,0);assert.match(child.stderr,/Capture directory already exists/);assert.equal(readFileSync(png,'utf8'),'original');
 }
});
test('Wrong starting Run count creates no directory and sends no mutation',async t=>{
 const home=fixture(t),out=join(home,'new');let queries=0;
 await assert.rejects(prepareCapture({argv:['--home',home,'--out',out],expectedRuns:1,evidenceName:'evidence.json',loadConversation:async()=>{queries++;return {runs:[1,2,3,4,5]};}}),/do not replay/);
 assert.equal(queries,1);assert.equal(existsSync(out),false);
});
test('Fresh capture bundle writes are exclusive and never replace image or evidence',async t=>{
 const home=fixture(t),out=join(home,'new');const prepared=await prepareCapture({argv:['--home',home,'--out',out],expectedRuns:1,evidenceName:'proof.json',loadConversation:async()=>({runs:[1]})});
 const image=join(out,'capture.png');await capture({screenshot:async()=>Buffer.from('first')},image);
 await assert.rejects(capture({screenshot:async()=>Buffer.from('second')},image),/EEXIST/);assert.equal(readFileSync(image,'utf8'),'first');
 saveEvidence(prepared.evidencePath,{ok:true});assert.throws(()=>saveEvidence(prepared.evidencePath,{ok:false}),/EEXIST/);assert.deepEqual(JSON.parse(readFileSync(prepared.evidencePath)),{ok:true});
});
test('Proof CLI requires explicit home and a fresh output directory',async()=>{
 await assert.rejects(prepareCapture({argv:[],expectedRuns:1,evidenceName:'proof.json'}),/Usage/);
});
