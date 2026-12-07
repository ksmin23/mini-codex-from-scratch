import type en from '../i18n/locales/en.json';
import type {Project} from './ProjectWorkspace';
export type SnapshotFields={snapshot_id:string|null;snapshot_binding:{local_path:string;files:number;total_bytes:number}|null;snapshot_transfer:string;snapshot_uploaded:number;snapshot_verification:string;snapshot_report:object|null;snapshot_root:string|null;environment_id:string|null;submission_state:string};
export function SnapshotChoice({p,t,value,onChange,disabled}:{p:Project;t:typeof en;value:string|null;onChange:(v:string|null)=>void;disabled:boolean}){
 const usable=p.snapshot&&p.snapshot.connection.id===p.folder?.id&&p.snapshot.folder_revision===p.folder_revision;
 return <label className="snapshot-choice"><input type="checkbox" checked={!!value} disabled={disabled||(!usable&&!value)} onChange={e=>onChange(e.target.checked?p.snapshot?.id||null:null)}/>{t.useSnapshot} · Hosted{value&&<code title={value}>{value.slice(0,8)}</code>}</label>;
}
export function SnapshotRun({run,t,onResume}:{run:SnapshotFields&{status:string;session_id:string|null;turn_id:string|null;cancel_requested:boolean;coding_task?:boolean|null;local_tools?:boolean};t:typeof en;onResume:()=>void}){
 if(!run.snapshot_id)return null;
 const tr=(s:string)=>t[('snapshotState_'+s) as keyof typeof en]||s;
 return <section className="snapshot-run" aria-label={t.hostedSnapshot}>
 <strong>{t.hostedSnapshot}</strong><span>{tr(run.status==='unknown'?'unknown':run.snapshot_transfer)} · {run.snapshot_uploaded}/{run.snapshot_binding?.files}</span>
 <p>{t.snapshotVerification}: {tr(run.snapshot_verification)}</p>
 <details><summary>{t.snapshotReferences}</summary><dl><dt>{t.snapshotId}</dt><dd>{run.snapshot_id}</dd><dt>{t.localFolder}</dt><dd>{run.snapshot_binding?.local_path}</dd><dt>Hosted</dt><dd>{run.snapshot_root}</dd><dt>{t.sessionId}</dt><dd>{run.session_id||'—'}</dd><dt>{t.environmentId}</dt><dd>{run.environment_id||'—'}</dd><dt>{t.turnId}</dt><dd>{run.turn_id||'—'}</dd></dl></details>
 <p className="status">{run.local_tools?t.localScope:run.coding_task?t.codingScope:t.snapshotReadOnly}</p>
 {run.status==='completed'&&run.snapshot_verification!=='fixture'&&<button onClick={onResume}>{t.checkSnapshot}</button>}
 {run.status==='unknown'&&run.submission_state==='prepared'&&run.session_id&&!run.cancel_requested&&<button onClick={onResume}>{t.resumeSnapshot}</button>}
 {run.snapshot_transfer==='expired'&&<p role="alert">{t.snapshotExpired}</p>}
 </section>;
}
