import {test} from 'node:test';
import {strict as assert} from 'node:assert';
// @ts-expect-error Read-only development CLI is plain JavaScript.
import {validateDecision,assertBuildReady} from '../scripts/desktop-check.mjs';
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
