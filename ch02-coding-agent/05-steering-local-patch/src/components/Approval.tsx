import {useEffect,useId,useRef,useState} from 'react';
import type en from '../i18n/locales/en.json';
import {useDismiss} from './ux';
type Labels=typeof en;
export type Review='auto_review'|'none';
export function reviewLabel(t:Labels,mode?:string|null){return mode==='none'?t.approvalNone:t.approvalAuto;}
export type ApprovalFields={approval_generation?:number;submission_state?:string;coding_task?:boolean|null;approval_requested?:string|null;approval_confirmed?:string|null;
 approval_state?:string;approval_reason?:string|null;approval_evidence?:Observation|null;approval_check?:Observation|null};
type Observation={generation?:number;state:string;reason:string|null;review:string|null;checked_at:string;session_id:string|null;turn_id:string|null};
export function ApprovalIndicator({t,coding,pinned,value='auto_review',onChange=()=>{},disabled=false}:{t:Labels;coding:boolean;pinned:boolean;value?:Review;onChange?:(value:Review)=>void;disabled?:boolean}){
 const [open,setOpen]=useState(false);const id=useId();const anchor=useRef<HTMLDivElement>(null);const trigger=useRef<HTMLButtonElement>(null);
 const close=()=>{setOpen(false);trigger.current?.focus();};useDismiss(open,anchor,close);
 useEffect(()=>{if(open)anchor.current?.querySelector<HTMLButtonElement>('[aria-checked="true"]')?.focus();},[open]);
 useEffect(()=>{if(disabled)setOpen(false);},[disabled]);
 const choices:Review[]=['auto_review','none'];
 return <div className="approval-anchor" ref={anchor} onKeyDown={e=>{
  if(!open)return;
  const items=Array.from(anchor.current?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]')||[]);
  const at=items.indexOf(document.activeElement as HTMLButtonElement);
  if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){e.preventDefault();items[e.key==='Home'?0:e.key==='End'?1:(at+(e.key==='ArrowDown'?1:-1)+2)%2]?.focus();}
  if(e.key==='Tab'){e.preventDefault();close();const next=e.shiftKey?anchor.current?.closest('form')?.querySelector<HTMLTextAreaElement>('textarea'):anchor.current?.parentElement?.querySelector<HTMLButtonElement>('.model-actions button');next?.focus();}
 }}>
 <button type="button" className="approval-trigger" ref={trigger} disabled={disabled} aria-label={t.approvalExplain} aria-expanded={open} aria-controls={id} aria-haspopup="menu" onClick={()=>setOpen(x=>!x)}>
 <span>{reviewLabel(t,value)}</span><small role="status">{pinned?t.approvalPinned:coding?t.approvalPlanned:t.approvalCodingOnly}</small><span aria-hidden="true">⌄</span></button>
 {open&&<div id={id} role="menu" aria-label={t.approvalMenu} className="approval-popover"><h3>{t.approvalMenu}</h3>
 {choices.map(mode=><button type="button" role="menuitemradio" disabled={disabled} key={mode} aria-checked={value===mode} className="approval-choice" onClick={()=>{onChange(mode);close();}}><span aria-hidden="true">{value===mode?'✓':'○'}</span><span><strong>{reviewLabel(t,mode)}</strong><small>{mode==='none'?t.approvalNoneDescription:t.approvalAutoDescription}</small></span></button>)}
 <p>{coding?t.approvalApplies:t.approvalCodingOnly}</p><p>{t.approvalLimits}</p>{pinned&&<p>{t.approvalPinnedNote}</p>}</div>}
 </div>;
}
function label(t:Labels,key:string){return t[key as keyof Labels]||t.approvalUnknown;}
export function ApprovalSummary({run,t,onCheck}:{run:ApprovalFields&{session_id:string|null};t:Labels;onCheck:()=>void}){
 if(run.coding_task===false)return null;
 const checking=!!run.approval_generation&&run.approval_check?.generation!==run.approval_generation;
 const status=run.approval_state||'unknown';const warning=run.approval_check?.state==='unknown'||run.approval_check?.state==='failed';
 return <div className={'approval-summary approval-'+status} aria-label={t.approvalMode}>
 <p role="status">{reviewLabel(t,run.approval_requested)} · {label(t,'approvalState_'+status)}</p>
 {run.approval_reason&&<p className="status">{label(t,run.approval_reason)}</p>}
 {(status==='failed'||status==='unknown'||warning)&&<p className="status">{label(t,run.submission_state==='prepared'?'approvalInputNotSent':run.submission_state==='submitted'?'approvalInputSubmitted':run.submission_state==='fixture'?'approvalFixture':'approvalInputUnknown')}</p>}
 {warning&&<p role="status">{t.approvalCurrentLookup}: {label(t,run.approval_check?.reason||'approvalLookupFailed')}</p>}
 {checking&&<p role="status">{t.approvalChecking}</p>}
 {status!=='not_applicable'&&run.approval_reason!=='approvalFixture'&&run.session_id&&<button type="button" disabled={checking} onClick={onCheck}>{t.approvalRecheck}</button>}
 </div>;
}
export function ApprovalDetails({run,t}:{run:ApprovalFields;t:Labels}){
 if(run.coding_task===false)return <p>{t.approvalMode}: {t.approvalState_not_applicable}</p>;
 return <div className="approval-details">
 <p>{t.approvalRequested}: <code>{run.approval_requested||t.unconfirmedOptions}</code></p>
 <p>{t.approvalConfirmed}: <code>{run.approval_evidence?.review||run.approval_confirmed||t.unconfirmedOptions}</code></p>
 <p>{t.approvalObserved}: {run.approval_evidence?.checked_at||t.unconfirmedOptions}</p>
 {run.approval_check&&<p>{t.approvalCurrentLookup}: {label(t,'approvalState_'+(run.approval_check.state==='confirmed'?'confirmed':run.approval_check.state==='failed'?'failed':'unknown'))} · {run.approval_check.checked_at}</p>}
 <p>{t.approvalDecisionUnobserved}</p></div>;
}
