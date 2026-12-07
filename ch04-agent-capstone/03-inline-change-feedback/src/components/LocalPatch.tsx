import {useEffect,useRef,useState} from 'react';
import type en from '../i18n/locales/en.json';
import {Dialog} from './ux';
import {InlineFeedback} from './InlineFeedback';
type Labels=typeof en;
type Patch={state:string;token?:string;run_id:string;project_name?:string;local_path?:string;snapshot_id?:string;fixture?:boolean;diff?:string;error?:string;changes?:{path:string;before_sha256:string|null;after_sha256:string|null}[]};
export function LocalPatch({rid,cid,t}:{rid:string;cid:string;t:Labels}){
 const generation=useRef(0);
 const confirmationToken=useRef<string | undefined>(undefined);
 const [opened,setOpened]=useState(false),[data,setData]=useState<Patch|null>(null),[busy,setBusy]=useState(false),[writing,setWriting]=useState(false),[confirm,setConfirm]=useState<'apply'|'restore'|null>(null),[error,setError]=useState<string|null>(null);
 async function call(action:string,body?:object){
  const r=await fetch('http://127.0.0.1:8765/api/runs/'+rid+'/patch'+action,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const d=await r.json();if(!r.ok)throw new Error(d.error);return d as Patch;
 }
 async function refresh(review=false){const seq=++generation.current;setBusy(true);setError(null);try{const next=await call(review?'/review':'',review?{}:undefined);if(seq===generation.current)setData(next);}catch(e){if(seq===generation.current)setError((e as Error).message);}finally{if(seq===generation.current)setBusy(false);}}
 useEffect(()=>{if(!opened)return;refresh();return()=>{generation.current++;};},[opened,rid]);
 async function apply(){++generation.current;setBusy(true);setWriting(true);setError(null);const action=confirm;setConfirm(null);try{setData(await call(action==='restore'?'/restore':'/apply',{token:confirmationToken.current,confirmed:true}));}catch(e){setError((e as Error).message);try{setData(await call(''));}catch{}}finally{++generation.current;setBusy(false);setWriting(false);}}
 async function stop(){const seq=generation.current;try{await call('/stop',{});}catch{if(seq===generation.current)setError('patchInterrupted');}}
 const label=(key:string)=>t[key as keyof Labels]||t.patchUnavailable;
 return <><button type="button" onClick={()=>{setOpened(true);setConfirm(null);setData(null);setError(null);}}>{t.patchReview}</button>
 {opened&&<Dialog title={confirm?t.patchConfirm:t.patchReview} closeLabel={t.close} busy={busy} onClose={()=>{setOpened(false);setConfirm(null);}}>
 <p>{t.patchScope}</p>{data?.fixture&&<p role="status">{t.patchFixture}</p>}
 {data&&<><p>{t.patchProject}: {data.project_name}</p><p className="folder-path">{data.local_path}</p><p>{t.patchBaseline}: <code>{data.snapshot_id}</code></p><p role="status">{label('patchState_'+data.state)}</p>
 {data.error&&<p role="alert">{label(data.error)}</p>}
 <ul>{data.changes?.map(c=><li key={c.path}>{c.before_sha256===null?t.patchAdd:c.after_sha256===null?t.patchDelete:t.patchModify}: <code>{c.path}</code></li>)}</ul>
 {!confirm&&data.diff&&<pre className="patch-diff" tabIndex={0}>{data.diff}</pre>}
 {!confirm&&<InlineFeedback key={rid} rid={rid} cid={cid} t={t}/>}
 {confirm&&<p>{t.patchConfirmNote} ({data.changes?.length})</p>}</>}
 {error&&<p role="alert">{label(error)}</p>}
 {confirm?<div className="dialog-actions"><button type="button" disabled={busy} onClick={()=>setConfirm(null)}>{t.cancel}</button><button type="button" disabled={busy} onClick={apply}>{confirm==='restore'?t.patchRestore:t.patchApply}</button></div>:
 <div className="dialog-actions"><button type="button" disabled={busy} onClick={()=>refresh(true)}>{t.patchCheck}</button><button type="button" disabled={busy} onClick={()=>refresh()}>{t.patchRefresh}</button>
 <button type="button" disabled={busy||data?.state!=='reviewed'} onClick={()=>{confirmationToken.current=data?.token;setConfirm('apply');}}>{t.patchApply}</button>
 {['recovery_required','applied'].includes(data?.state||'')&&<button type="button" disabled={busy} onClick={()=>{confirmationToken.current=data?.token;setConfirm('restore');}}>{t.patchRestore}</button>}
 {(writing||['applying','restoring'].includes(data?.state||''))&&<button type="button" onClick={stop}>{t.patchStop}</button>}</div>}
 </Dialog>}</>;
}
