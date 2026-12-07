import { useEffect, useRef, useState } from 'react';
import type en from '../i18n/locales/en.json';
import { MarkdownAnswer } from './MarkdownAnswer';
import { invoke, isTauri } from '@tauri-apps/api/core';
type Labels=typeof en;
const API='http://127.0.0.1:8765/api';
export type Attachment={id:string;name:string;size:number;sha256:string;path:string};
export type Artifact={id:string;run_id:string;session_id:string;turn_id:string;name:string;size:number;sha256:string;origin:string};
export function readAttachments(cid:string|null):Attachment[]{
  try{return JSON.parse(localStorage.getItem('mini-codex-attachments-'+(cid||'new'))||'[]');}catch{return [];}
}
async function call(path:string,body?:object){
  const response=await fetch(API+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await response.json();if(!response.ok)throw Error(data.error);return data;
}
export function AttachmentComposer({t,files,disabled,onFiles,onBusy,onError,onExample}:{
 t:Labels;files:Attachment[];disabled:boolean;onFiles:(f:Attachment[])=>void;onBusy:(b:boolean)=>void;onError:(e:string)=>void;onExample:(kind:'memo'|'csv')=>void;
}){
 const input=useRef<HTMLInputElement>(null);
 async function upload(rows:{name:string;text:string}[],example:false|'memo'|'csv'=false){
  onBusy(true);onError('');let next=[...files];
  try{
   if(next.length+rows.length>3)throw Error('invalidAttachment');
   const sizes=rows.map(r=>new TextEncoder().encode(r.text).length);
   if(sizes.some(n=>n>65536)||next.reduce((n,f)=>n+f.size,0)+sizes.reduce((a,b)=>a+b,0)>131072)throw Error('attachmentTooLarge');
   for(const row of rows){next=[...next,await call('/attachments',row)];onFiles(next);}
   if(example)onExample(example);
  }catch(e){onError(e instanceof Error?e.message:'invalidAttachment');}finally{onBusy(false);}
 }
 return <><div className="attachment-tools">
  <button type="button" className="icon-button" aria-label={t.attachFile} title={t.attachFile} disabled={disabled} onClick={()=>input.current?.click()}>＋</button>
  <button type="button" disabled={disabled} onClick={async()=>{onBusy(true);try{const example=await call('/examples/meeting-notes');await upload([example],'memo');}catch{onError('connectionFailed');}finally{onBusy(false);}}}>{t.exampleMemo}</button>
  <button type="button" disabled={disabled} onClick={async()=>{onBusy(true);try{const example=await call('/examples/sales');await upload([example],'csv');}catch{onError('connectionFailed');}finally{onBusy(false);}}}>{t.exampleSales}</button>
  <input ref={input} className="sr-only" aria-label={t.attachFile} type="file" accept=".txt,.md,.csv,text/plain,text/markdown,text/csv" multiple disabled={disabled} onChange={async e=>{
   const selected=Array.from(e.target.files||[]);e.target.value='';onBusy(true);
   try{const rows=await Promise.all(selected.map(async f=>{if(f.size>65536)throw Error('attachmentTooLarge');return{name:f.name,text:new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer())};}));if(rows.length)await upload(rows);}catch(e){onError(e instanceof Error&&e.message==='attachmentTooLarge'?e.message:'invalidAttachment');}finally{onBusy(false);}
  }}/>
 </div>{files.length>0&&<ul className="attachment-list" aria-label={t.attachments}>{files.map(f=><li key={f.id}><span>{f.name} · {f.size} B</span><button type="button" aria-label={t.removeAttachment+': '+f.name} disabled={disabled} onClick={async()=>{onBusy(true);try{await call('/attachments/'+f.id+'/remove',{});onFiles(files.filter(a=>a.id!==f.id));}catch(e){onError(e instanceof Error?e.message:'connectionFailed');}finally{onBusy(false);}}}>×</button></li>)}</ul>}</>;
}
export function ArtifactPanel({t,rid,aid,onClose}:{t:Labels;rid:string;aid:string;onClose:()=>void}){
 const [data,setData]=useState<{artifact:Artifact;text:string;table:{columns:string[];rows:string[][];row_count:number;truncated:boolean}|null}|null>(null);const [error,setError]=useState('');const [saved,setSaved]=useState('');const [busy,setBusy]=useState(false);const [retry,setRetry]=useState(0);
 const [narrow,setNarrow]=useState(()=>matchMedia('(max-width:900px)').matches);const panel=useRef<HTMLElement>(null);
 useEffect(()=>{const query=matchMedia('(max-width:900px)');const change=()=>setNarrow(query.matches);query.addEventListener('change',change);return()=>query.removeEventListener('change',change);},[]);
 useEffect(()=>{const previous=document.activeElement as HTMLElement|null;panel.current?.querySelector<HTMLButtonElement>('button')?.focus();return()=>previous?.focus();},[]);
 useEffect(()=>{const escape=(e:KeyboardEvent)=>{if(e.key==='Escape'&&!e.defaultPrevented&&!document.querySelector('dialog[open]')){e.preventDefault();onClose();}};document.addEventListener('keydown',escape);return()=>document.removeEventListener('keydown',escape);},[onClose]);
 useEffect(()=>{let disposed=false;setData(null);setError('');setSaved('');call(`/runs/${rid}/artifacts/${aid}`).then(value=>{if(!disposed)setData(value);}).catch(e=>{if(!disposed)setError(e.message);});return()=>{disposed=true;};},[rid,aid,retry]);
 async function download(){
  setBusy(true);setError('');setSaved('');try{
   const response=await fetch(API+`/runs/${rid}/artifacts/${aid}/download`);
   if(!response.ok)throw Error((await response.json()).error);
   if(isTauri()){
    try{setSaved(await invoke<string>('save_document',{bytes:Array.from(new Uint8Array(await response.arrayBuffer())),name:data?.artifact.name||'team-email.md'}));}
    catch{throw Error('downloadFailed');}
    return;
   }
   const blob=await response.blob();const link=document.createElement('a');const url=URL.createObjectURL(blob);
   link.href=url;link.download=data?.artifact.name||'team-email.md';document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }catch(e){setError(e instanceof Error?e.message:'artifactUnavailable');}finally{setBusy(false);}
 }
 return <>{narrow&&<button className="artifact-backdrop" tabIndex={-1} aria-label={t.close} onClick={onClose}/>}
 <aside ref={panel} className="artifact-panel" role={narrow?'dialog':'complementary'} aria-label={t.documentPanel} aria-modal={narrow||undefined} onKeyDown={e=>{
  if(!narrow||e.key!=='Tab')return;const items=Array.from(e.currentTarget.querySelectorAll<HTMLButtonElement>('button:not(:disabled)'));const first=items[0],last=items.at(-1);
  if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus();}
 }}>
  <div className="artifact-heading"><h2>{data?.artifact.name||t.documentPanel}</h2><button type="button" className="icon-button" aria-label={t.close} onClick={onClose}>×</button></div>
  <div className="artifact-content">{!data&&!error&&<p role="status">{t.connecting}</p>}{error&&<p role="alert">{t[error as keyof Labels]||t.artifactUnavailable}</p>}
   {data&&<><p className="status">{data.artifact.origin==='fixture'?t.fixture:t.agents} · {data.artifact.size} B</p><p className="status">{t.runId}: <code>{data.artifact.run_id}</code></p>
   {data.table?<><div className="table-scroll"><table><thead><tr>{data.table.columns.map(c=><th key={c}>{c}</th>)}</tr></thead><tbody>{data.table.rows.map((row,i)=><tr key={i}>{row.map((cell,j)=><td key={j}>{cell}</td>)}</tr>)}</tbody></table></div>{data.table.truncated&&<p>{t.csvPreviewLimit}</p>}</>:<MarkdownAnswer text={data.text} linkErrorLabel={t.linkFailed}/>}<details><summary>SHA-256</summary><code className="artifact-hash">{data.artifact.sha256}</code></details></>}
  </div><div className="artifact-footer">{saved&&<p role="status" className="status">{t.documentSaved}: {saved}</p>}{error&&<button onClick={()=>setRetry(x=>x+1)}>{t.retry}</button>}<button className="primary" disabled={!data||busy} onClick={download}>{t.downloadDocument}</button></div>
 </aside></>;
}
