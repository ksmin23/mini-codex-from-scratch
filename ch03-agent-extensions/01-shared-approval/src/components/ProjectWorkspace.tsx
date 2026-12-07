import {useEffect,useRef,useState} from 'react';
import {invoke,isTauri} from '@tauri-apps/api/core';
import type en from '../i18n/locales/en.json';
import {Dialog,menuKeys,useDismiss} from './ux';
export type Labels=typeof en;
export type Folder={id:string;path:string;device:number;inode:number};
export type FileEntry={path:string;size:number;reason:string|null;sha256?:string};
export type Snapshot={id:string;project_id:string;review_id:string;connection:Folder;folder_revision:number;created_at:string;entries:FileEntry[];total_bytes:number};
export type Project={id:string;name:string;folder:Folder|null;folder_status:string;folder_revision:number;snapshot:Snapshot|null;execution_environment?:string};
type Review={id:string;entries:FileEntry[];connection:Folder;folder_revision:number};
export async function workspaceCall(path:string,body?:object,signal?:AbortSignal){
 const response=await fetch('http://127.0.0.1:8765/api'+path,body===undefined?{signal}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal});
 const data=await response.json();if(!response.ok)throw Object.assign(Error(data.error||'storageFailed'),{confirmed:true});return data;
}
export function FolderChoice({t,path,onChange,fixture=false,disabled=false,onBusy}:{t:Labels;path:string|null;onChange:(p:string|null)=>void;fixture?:boolean;disabled?:boolean;onBusy?:(b:boolean)=>void}){
 const [busy,setBusy]=useState(false),[error,setError]=useState('');
 async function choose(){setBusy(true);onBusy?.(true);setError('');try{
  const chosen=isTauri()?await invoke<string|null>('choose_code_folder'):fixture?(await workspaceCall('/workspace/fixture-folder')).path:null;
  if(chosen)onChange(chosen);
 }catch{setError(t.folderUnavailable);}finally{setBusy(false);onBusy?.(false);}}
 return <section className="folder-choice"><p>{t.localFolderOptional}</p>{path&&<code className="folder-path">{path}</code>}
 <div className="folder-actions"><button type="button" disabled={disabled||busy||(!isTauri()&&!fixture)} onClick={choose}>{path?t.changeFolder:t.chooseFolder}{!isTauri()&&fixture?' · Fixture':''}</button>{path&&<button type="button" disabled={disabled||busy} onClick={()=>onChange(null)}>{t.removeSelection}</button>}</div>
 {!isTauri()&&!fixture&&<p className="status">{t.workspaceUnsupported}</p>}{error&&<p role="alert">{error}</p>}<p className="status">{t.noUploadOnConnect}</p></section>;
}
export function ProjectFolderMenu({p,t,onManage,disabled}:{p:Project;t:Labels;onManage:(id:string,disconnect?:boolean)=>void;disabled:boolean}){
 const [open,setOpen]=useState(false);const ref=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null);
 function close(){setOpen(false);trigger.current?.focus();}useDismiss(open,ref,close);
 return <div className="project-menu-anchor" ref={ref}><button type="button" ref={trigger} disabled={disabled} className="icon-button" aria-label={t.projectFolder+': '+p.name} aria-haspopup="menu" aria-expanded={open} onClick={()=>setOpen(!open)} onKeyDown={e=>{if(e.key==='ArrowDown'){e.preventDefault();setOpen(true);}}}>⋯</button>
 {open&&<div className="project-menu" role="menu" onKeyDown={menuKeys}><button role="menuitem" autoFocus onClick={()=>{close();onManage(p.id);}}>{p.folder?t.changeFolder:t.connectFolder}</button><button role="menuitem" disabled={!p.folder} onClick={()=>{close();onManage(p.id,true);}}>{t.disconnectFolder}</button></div>}</div>;
}
export function FolderDialog({p,t,fixture,onClose,onUpdated,disconnect=false}:{p:Project;t:Labels;fixture:boolean;onClose:()=>void;onUpdated:()=>Promise<unknown>;disconnect?:boolean}){
 const [path,setPath]=useState<string|null>(p.folder?.path||null),[busy,setBusy]=useState(false),[picking,setPicking]=useState(false),[error,setError]=useState(''),[uncertain,setUncertain]=useState(false),[confirm,setConfirm]=useState(disconnect);
 const tr=(s:string)=>t[s as keyof Labels]||t.folderUnavailable;
 async function save(next:string|null){setBusy(true);setError('');try{await workspaceCall('/projects/'+p.id+'/folder',{path:next,revision:p.folder_revision});await onUpdated();onClose();}catch(e){setError(tr(e instanceof Error?e.message:'storageFailed'));if(!(e as {confirmed?:boolean}).confirmed){setUncertain(true);setError(t.folderSaveUnknown);}}finally{setBusy(false);}}
 return <Dialog title={t.projectFolder} closeLabel={t.close} busy={busy||picking} onClose={onClose}><p>{p.name}</p><p className="status">{tr(p.folder_status)}</p><code className="folder-path">{p.folder?.path||t.folderDisconnected}</code>
 {confirm?<><p>{t.disconnectConfirm}</p><div className="dialog-actions"><button disabled={busy} onClick={()=>setConfirm(false)}>{t.cancel}</button><button disabled={busy||uncertain} onClick={()=>save(null)}>{t.disconnectFolder}</button></div></>:<>
 <FolderChoice t={t} path={path} onChange={setPath} fixture={fixture} disabled={busy||uncertain} onBusy={setPicking}/><p className="status">{t.futureRunsOnly}</p>
 <div className="dialog-actions">{p.folder&&<button disabled={busy||picking||uncertain} onClick={()=>setConfirm(true)}>{t.disconnectFolder}</button>}<button disabled={busy||picking} onClick={onClose}>{t.cancel}</button><button className="primary" disabled={busy||picking||uncertain||!path||(path===p.folder?.path&&p.folder_status==='folderConnected')} onClick={()=>save(path)}>{t.saveFolder}</button></div></>}
 {error&&<p role="alert">{error}</p>}<button type="button" disabled={busy||picking} onClick={async()=>{setBusy(true);try{await onUpdated();onClose();}catch{setError(t.storageFailed);}finally{setBusy(false);}}}>{t.checkFolderAgain}</button>
 </Dialog>;
}
export function FileReviewDialog({p,t,onClose,onUpdated}:{p:Project;t:Labels;onClose:()=>void;onUpdated:()=>Promise<unknown>}){
 const [review,setReview]=useState<Review|null>(null),[selected,setSelected]=useState<string[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState(''),[uncertain,setUncertain]=useState(false),[snapshot,setSnapshot]=useState<Snapshot|null>(null);
 const [scanning,setScanning]=useState(false);const scanRequest=useRef<AbortController|null>(null);
 useEffect(()=>()=>scanRequest.current?.abort(),[]);
 function close(){scanRequest.current?.abort();onClose();}
 const requestId=useRef(crypto.randomUUID());const tr=(s:string)=>t[s as keyof Labels]||t.folderUnavailable;
 async function scan(){const controller=new AbortController();scanRequest.current?.abort();scanRequest.current=controller;setScanning(true);setError('');setReview(null);setSnapshot(null);setUncertain(false);try{const r:Review=await workspaceCall('/projects/'+p.id+'/review',{},controller.signal);if(controller.signal.aborted)return;setReview(r);setSelected(r.entries.filter(e=>!e.reason).map(e=>e.path));requestId.current=crypto.randomUUID();}catch(e){if(!controller.signal.aborted)setError(tr(e instanceof Error?e.message:''));}finally{if(!controller.signal.aborted)setScanning(false);}}
 const total=review?.entries.filter(e=>selected.includes(e.path)).reduce((sum,e)=>sum+e.size,0)||0;
 const invalid=!selected.length||selected.length>200||total>2097152;
 async function confirm(){if(!review)return;setBusy(true);setError('');try{const result=await workspaceCall('/projects/'+p.id+'/snapshots',{review_id:review.id,paths:selected,request_id:requestId.current});setSnapshot(result);await onUpdated();}catch(e){setError(tr(e instanceof Error?e.message:''));if(!(e as {confirmed?:boolean}).confirmed){setUncertain(true);setError(t.snapshotSaveUnknown);}else if((e as Error).message==='snapshotChanged'){setReview(null);}}finally{setBusy(false);}}
 return <Dialog title={t.reviewFiles} closeLabel={t.close} busy={busy} onClose={close}><p>{p.name}</p><code className="folder-path">{p.folder?.path}</code><p className="status">{t.snapshotLimits}</p>
 {!review&&!snapshot&&<button disabled={busy||scanning} onClick={scan}>{scanning?t.scanningFiles:t.scanFiles}</button>}
 {review&&!snapshot&&<><p>{selected.length} {t.filesCount} · {total} B</p><div className="file-review-list">{review.entries.map(e=><label key={e.path} className={e.reason?'excluded-file':''}><input type="checkbox" disabled={busy||uncertain||!!e.reason} checked={!e.reason&&selected.includes(e.path)} onChange={()=>{setSelected(old=>old.includes(e.path)?old.filter(s=>s!==e.path):[...old,e.path]);requestId.current=crypto.randomUUID();}}/><span><code>{e.path}</code><small>{e.reason?tr(e.reason):e.size+' B'}</small></span></label>)}</div><p className="status">{t.snapshotNoRun}</p>{invalid&&<p role="alert">{t.workspaceLimits}</p>}<button disabled={busy||uncertain} onClick={scan}>{t.scanFiles}</button><button className="primary" disabled={busy||uncertain||invalid} onClick={confirm}>{t.confirmSnapshot}</button></>}
 {snapshot&&<section className="snapshot-result" role="status"><strong>{t.snapshotSaved}</strong><code>{snapshot.id}</code><p>{snapshot.entries.length} {t.filesCount} · {snapshot.total_bytes} B</p><p>{t.snapshotNoRun}</p></section>}
 {error&&<p role="alert">{error}</p>}{uncertain&&<button disabled={busy} onClick={async()=>{setBusy(true);try{const rows:Snapshot[]=await workspaceCall('/projects/'+p.id+'/snapshots');const match=rows.find(s=>s.id===requestId.current);if(match){setSnapshot(match);await onUpdated();setError('');}else setError(t.snapshotNotFound);setUncertain(false);}catch{setError(t.storageFailed);}finally{setBusy(false);}}}>{t.checkSnapshot}</button>}
 <div className="dialog-actions"><button disabled={busy} onClick={close}>{snapshot?t.close:t.cancel}</button></div></Dialog>;
}
