import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {mkdtempSync,mkdirSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
// @ts-expect-error Read-only development CLI is plain JavaScript.
import {validateDecision,assertBuildReady,checkBuildHelper} from '../scripts/desktop-check.mjs';
const paths=['/build/source','/build/bundle'];const digest='a'.repeat(64);
const allowed=()=>paths.map(Path=>({Path,'SHA-256':digest,Rule:'Allowed (Binary, Transitive)\nlast access date: example','Expected Decision':'Allowed by rule'}));
test('Desktop gate accepts only matching currently allowed source and bundle',()=>assert.equal(validateDecision(allowed(),paths,[digest,digest]).length,2));
test('Desktop gate rejects observed unregistered state and explicit block',()=>{
 for(const [Rule,decision] of [['None','Unknown - cannot evaluate statically'],['Blocked (Binary)','Blocked by rule']]){
  const rows=allowed();rows[1].Rule=Rule;rows[1]['Expected Decision']=decision;assert.throws(()=>validateDecision(rows,paths,[digest,digest]));
 }
});
test('Desktop gate rejects changed bytes, wrong lookup target, and missing verdict',()=>{
 assert.throws(()=>validateDecision(allowed(),paths,[digest,'b'.repeat(64)]));
 const rows=allowed();rows[1].Path='/other';assert.throws(()=>validateDecision(rows,paths,[digest,digest]));
 assert.throws(()=>validateDecision([],paths,[digest,digest]));
});

test('Desktop build stops if app is running or process lookup fails',()=>{
 assert.doesNotThrow(()=>assertBuildReady(()=>({status:1})));
 assert.throws(()=>assertBuildReady(()=>({status:0,stdout:'123'})));
 assert.throws(()=>assertBuildReady(()=>({status:2})));
});

test('Desktop gate distinguishes daemon lookup failure from missing compiler output rule',()=>{
 const rows=allowed();rows[1].Rule='Could not communicate with daemon';rows[1]['Expected Decision']='Could not communicate with daemon';
 assert.throws(()=>validateDecision(rows,paths,[digest,digest]),/Santa 데몬 조회 실패/);
 rows[1].Rule='None';rows[1]['Expected Decision']='Unknown - cannot evaluate statically';
 assert.throws(()=>validateDecision(rows,paths,[digest,digest]),/현재 빌드의 Santa 허용 규칙이 없습니다/);
});

test('cached Cargo helper requires its own matching hash and allow decision',()=>{
 const [row]=allowed();const helper=[row.Path];
 assert.equal(validateDecision([row],helper,[digest]).length,1);
 assert.throws(()=>validateDecision([{...row,Rule:'Blocked (Binary)'}],helper,[digest]));
 assert.throws(()=>validateDecision([row],helper,['b'.repeat(64)]));
});

test('only the helper selected by Cargo is queried despite an older sibling',()=>{
 const root=mkdtempSync(join(tmpdir(),'mini-cargo-check-'));
 try{
  const active=join(root,'current','build-script-build');
  for(const name of ['current','old']){
   mkdirSync(join(root,name));writeFileSync(join(root,name,'build-script-build'),name);
  }
  let queries=0;
  checkBuildHelper(active,(_command:string,args:string[])=>{
   queries++;assert.deepEqual(args.slice(args.indexOf('Expected Decision')+1),[active]);
   return {status:0,stdout:JSON.stringify([{...allowed()[0],Path:active,'SHA-256':createHash('sha256').update('current').digest('hex')}])};
  });
  assert.equal(queries,1);
 }finally{rmSync(root,{recursive:true,force:true});}
});
