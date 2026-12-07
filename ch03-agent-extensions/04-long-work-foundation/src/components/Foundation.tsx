import {useEffect,useState} from 'react';
import type en from '../i18n/locales/en.json';
type Goal={id:string;title:string;state:string;reason:string|null;revision:number;constraints:string[];limits:{inputs:number;tokens:number};reserved:{inputs:number};tokens:number;deadline_at:number};
type RecordRow={id:string;goal_id?:string;state?:string;terminal?:boolean;remote_ref?:string;version?:number;source_run_ids?:string[];decisions?:string[];constraints?:string[];references_valid?:boolean};
export type FoundationSnapshot={revision:number;goals:Goal[];records:RecordRow[];last_checked_at:number};
const API='http://127.0.0.1:8765/api';
export function newerFoundation(previous:FoundationSnapshot|null,next:FoundationSnapshot){return previous&&previous.revision>next.revision?previous:next;}
export function FoundationCard({cid,t}:{cid:string;t:typeof en}){
 const [data,setData]=useState<FoundationSnapshot|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[offline,setOffline]=useState(false);
 const tr=(k:string)=>(t as Record<string,string>)[k]||t.foundationConflict;
 useEffect(()=>{let disposed=false;setData(null);setError('');let running=false;
  const refresh=async()=>{if(running)return;running=true;try{const r=await fetch(API+'/conversations/'+cid+'/foundation');if(!r.ok)throw Error();const next=await r.json();if(!disposed){setData(previous=>newerFoundation(previous,next));setOffline(false);}}catch{if(!disposed)setOffline(true);}finally{running=false;}};
  void refresh();const timer=setInterval(refresh,1000);return()=>{disposed=true;clearInterval(timer);};
 },[cid]);
 async function act(action:string,g?:Goal){setBusy(true);setError('');try{
  const r=await fetch(API+'/conversations/'+cid+'/foundation',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,goal_id:g?.id,revision:g?.revision,request_id:crypto.randomUUID()})});const next=await r.json();if(!r.ok){setError(next.error||'foundationConflict');return;}setData(previous=>newerFoundation(previous,next));
 }catch{setError('connectionFailed');}finally{setBusy(false);}}
 const button=(action:string,g?:Goal,disabled=false)=><button key={action} type="button" disabled={busy||offline||disabled} onClick={()=>void act(action,g)}>{tr('foundation_'+action)}</button>;
 return <section className="foundation-card" aria-label={t.foundationTitle}>
  <h2>{t.foundationTitle}</h2><p className="foundation-fixture">{t.foundationFixture}</p>
  {offline&&<p role="status">{t.foundationOffline}</p>}{error&&<p role="alert">{tr(error)}</p>}
  {!data?.goals.length&&button('create')}
  {data?.goals.map(g=>{const intents=data.records.filter(r=>r.goal_id===g.id&&r.state&&r.remote_ref!==undefined),pending=intents.some(i=>['prepared','submitting','unknown'].includes(i.state||'')||i.state==='submitted'&&!i.terminal);return <article key={g.id}>
   <h3>{g.title}</h3><p role="status">{tr('foundationState_'+g.state)} · {t.foundationRevision} {g.revision}</p>
   {g.reason&&<p role="alert">{tr(g.reason)}</p>}
   <p>{t.foundationInputs}: {g.reserved.inputs}/{g.limits.inputs} · {t.foundationTokens}: {g.tokens}/{g.limits.tokens}</p>
   <p>{t.foundationDeadline}: {new Date(g.deadline_at*1000).toLocaleString()}</p>
   <div className="foundation-actions">
    {g.state==='draft'&&button('ready',g)}{g.state==='ready'&&button('start',g)}
    {g.state==='running'&&<>{button('dispatch',g,pending)}{button('pause',g)}{button('complete',g,pending)}</>}
    {['paused_user','awaiting_user','paused_budget','failed'].includes(g.state)&&button('resume',g)}
    {!['cancelled','completed','stopping'].includes(g.state)&&button('cancel',g)}
    {!['draft','cancelled','completed'].includes(g.state)&&<>{button('settle',g,!pending)}{button('missing',g,!pending)}{button('lookup',g)}{button('expire',g)}{button('summary',g)}</>}
   </div>
   <details><summary>{t.foundationDetails}</summary><h4>{t.foundationConstraints}</h4><ul>{g.constraints.map(c=><li key={c}>{c}</li>)}</ul>
    <p>{t.foundationObserved}: {new Date(data.last_checked_at*1000).toLocaleTimeString()}</p>
    {intents.map(i=><p key={i.id}>{i.terminal?t.foundationRemoteDone:tr('foundationIntent_'+i.state)} · {i.remote_ref||t.foundationUnknown}</p>)}
    {data.records.filter(r=>r.goal_id===g.id&&r.version).map(s=><section key={s.id}><h4>{t.foundationSummary} v{s.version}</h4>{s.references_valid===false&&<p role="alert">{t.foundationRelation}</p>}<p>{s.decisions?.join(' · ')}</p>{s.source_run_ids?.map(id=><a key={id} href={'#run-'+id}>{t.foundationSource}: {id.slice(0,8)}</a>)}</section>)}
   </details>
  </article>;})}
 </section>;
}
