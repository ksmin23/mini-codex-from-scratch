/** Guard real-API proof inputs before mutations and preserve each capture bundle. */
import {existsSync,mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import {dirname,join,resolve} from 'node:path';
import {parseArgs} from 'node:util';
export const API='http://127.0.0.1:8765/api';

export async function prepareCapture({argv,expectedRuns,evidenceName,loadConversation=async refs=>{
 const response=await fetch(API+'/conversations/'+encodeURIComponent(refs.conversation_id));
 if(!response.ok)throw Error('Cannot read proof conversation: HTTP '+response.status);
 return response.json();
}}){
 const {values}=parseArgs({args:argv,options:{home:{type:'string'},out:{type:'string'}}});
 if(!values.home||!values.out)throw Error('Usage: --home <proof-home> --out <new-capture-directory>');
 const home=resolve(values.home),out=resolve(values.out);
 if(existsSync(out))throw Error('Capture directory already exists; choose a new --out directory.');
 const refs=JSON.parse(readFileSync(join(home,'refs.json'),'utf8'));
 const before=await loadConversation(refs);
 if(before.runs?.length!==expectedRuns)throw Error('Unexpected starting Run count; do not replay this proof.');
 // Reserve a fresh bundle atomically only after checking the saved live state.
 mkdirSync(dirname(out),{recursive:true});mkdirSync(out);
 return {home,out,refs,before,evidencePath:join(out,evidenceName)};
}

export async function capture(page,path){
 const bytes=await page.screenshot();
 writeFileSync(path,bytes,{flag:'wx'});
}
export function saveEvidence(path,value){writeFileSync(path,JSON.stringify(value,null,2)+'\n',{flag:'wx'});}
