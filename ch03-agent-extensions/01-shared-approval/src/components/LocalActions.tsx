import {useState} from 'react';
import type en from '../i18n/locales/en.json';
export type LocalAction={id:string;name:string;state:string;delivery:string;revision:number;policy:string;snapshot_id:string;target_hash:string;files:number;command:string[];expires_at:number;execution_count:number;error:string|null;result:{tests:string;counts:{tests_run:number;failures:number;errors:number;skipped:number}|null;exit_code:number;output:string;truncated:boolean;duration_seconds:number;fixture:boolean}|null};
type Labels=typeof en;
export function LocalActions({rid,actions,t,onRefresh}:{rid:string;actions:LocalAction[];t:Labels;onRefresh:()=>void}){
 const [busy,setBusy]=useState(false),[error,setError]=useState('');
 const label=(key:string)=>(t as Record<string,string>)[key]||key;
 async function decide(a:LocalAction,decision:string){
  setBusy(true);setError('');
  try{const response=await fetch(`http://127.0.0.1:8765/api/runs/${rid}/local-actions/${a.id}/decision`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({decision,revision:a.revision})});
   if(!response.ok){const body=await response.json();throw Error(body.error||'localLookupFailed');}
  }catch(e){setError(label(e instanceof Error?e.message:'localLookupFailed'));}
  finally{setBusy(false);onRefresh();}
 }
 return <section className="local-actions" aria-label={t.localActions}>{actions.map(a=><div className="local-action" key={a.id} data-action-id={a.id}>
  <h3>{t.localActions}</h3><p>{t.localScope}</p><p><strong>{label('localState_'+a.state)}</strong> · {t.localDelivery}: {label('localDelivery_'+a.delivery)}</p>
  <p>{t.localTarget}: <code>{a.snapshot_id}</code> · {a.files} {t.filesCount}</p>
  <details><summary>{t.localDetails}</summary><p>{t.localHash}: <code>{a.target_hash}</code></p><pre>{a.command.join(' ')}</pre><p>{t.localLimits}</p><p>{t.localExecutionCount}: {a.execution_count}</p><p>{t.localExpires}: {new Date(a.expires_at*1000).toLocaleString()}</p></details>
  <details><summary>{t.localTrustShort}</summary><p>{t.localTrust}</p></details>{a.error&&<p role="alert">{label(a.error)}</p>}
  {a.state==='pending'&&<p>{t.localWaitUsage}</p>}
  {a.state==='pending'&&<div className="local-decisions"><button disabled={busy||actions.find(x=>x.delivery!=='confirmed')?.id!==a.id} onClick={()=>void decide(a,'approve')}>{t.localApprove}</button><button disabled={busy||actions.find(x=>x.delivery!=='confirmed')?.id!==a.id} onClick={()=>void decide(a,'deny')}>{t.localDeny}</button></div>}
  {a.result&&<div className="local-result"><p>{t.localTestResult}: <strong>{label('localTests_'+a.result.tests)}</strong> · {t.localExit}: {a.result.exit_code} · {a.result.duration_seconds}s</p>
   {a.result.counts&&<p>{t.localCounts}: {JSON.stringify(a.result.counts)}</p>}{a.result.fixture&&<p>{t.localFixture}</p>}
   <details><summary>{t.localOutput}</summary><pre>{a.result.output}</pre>{a.result.truncated&&<p>{t.localTruncated}</p>}</details></div>}
 </div>)}{error&&<p role="alert">{error}</p>}</section>;
}
