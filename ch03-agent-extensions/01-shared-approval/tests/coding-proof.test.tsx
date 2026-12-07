import {test} from 'node:test';
import {strict as assert} from 'node:assert';
// @ts-expect-error Proof guard uses Node JavaScript to match the live CLI.
import {assertProofTarget} from './support/coding/live_support.mjs';
function fixture(){const refs={project_id:'project',conversation_id:'conversation',snapshot_id:'snapshot'},folder={id:'connection',path:'/proof/source'};
 return {refs,conversation:{id:'conversation',project_id:'project',runs:[]},workspace:{selection:{project_id:'other',conversation_id:'other'},projects:[{id:'project',folder,folder_revision:1,folder_status:'folderConnected',snapshot:{id:'snapshot'}}]},snapshots:[{id:'snapshot',project_id:'project',connection:folder,folder_revision:1,entries:[{path:'app.py',size:1,sha256:'a'.repeat(64)},{path:'tests/test_app.py',size:2,sha256:'b'.repeat(64)}]}]};}
test('Paid proof binds its expected conversation even when current selection differs',()=>{const x=fixture();assert.doesNotThrow(()=>assertProofTarget(x.refs,x.conversation,x.workspace,x.snapshots,'/proof/source',[{path:'app.py',size:1,sha256:'a'.repeat(64)},{path:'tests/test_app.py',size:2,sha256:'b'.repeat(64)}]));});
test('Paid proof rejects wrong project, connection, snapshot, file scope or source',()=>{
 for(const mutate of [(x:any)=>x.conversation.project_id='other',(x:any)=>x.workspace.projects[0].folder={id:'other',path:'/private/code'},(x:any)=>x.snapshots[0].folder_revision=2,(x:any)=>x.snapshots[0].entries.push({path:'.env'}),(x:any)=>x.workspace.projects[0].snapshot.id='other',(x:any)=>x.snapshots[0].entries[0].sha256='wrong']){const x=fixture();mutate(x);assert.throws(()=>assertProofTarget(x.refs,x.conversation,x.workspace,x.snapshots,'/proof/source',[{path:'app.py',size:1,sha256:'a'.repeat(64)},{path:'tests/test_app.py',size:2,sha256:'b'.repeat(64)}]));}
});
test('Paid proof refuses already submitted conversations',()=>{const x=fixture();(x.conversation.runs as object[]).push({id:'already-submitted'});assert.throws(()=>assertProofTarget(x.refs,x.conversation,x.workspace,x.snapshots,'/proof/source',[{path:'app.py',size:1,sha256:'a'.repeat(64)},{path:'tests/test_app.py',size:2,sha256:'b'.repeat(64)}]));});
