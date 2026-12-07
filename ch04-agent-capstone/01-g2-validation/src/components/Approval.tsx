import {useEffect,useId,useRef,useState} from 'react';
import type en from '../i18n/locales/en.json';
import {useDismiss} from './ux';
type Labels=typeof en;
export type Review='auto_review'|'none';
export function reviewLabel(t:Labels,mode?:string|null){return mode==='none'?t.approvalNone:t.approvalAuto;}
export type ApprovalFields={skill?:unknown;approval_generation?:number;submission_state?:string;coding_task?:boolean|null;approval_requested?:string|null;approval_confirmed?:string|null;
 approval_state?:string;approval_reason?:string|null;approval_evidence?:Observation|null;approval_check?:Observation|null};
type Observation={generation?:number;state:string;reason:string|null;review:string|null;checked_at:string;session_id:string|null;turn_id:string|null};
export function ApprovalIndicator({t,coding,pinned,value='auto_review',onChange=()=>{},disabled=false,local=false,localReady=false,waiting=false,onLocalChange=()=>{}}:{t:Labels;coding:boolean;pinned:boolean;value?:Review;onChange?:(value:Review)=>void;disabled?:boolean;local?:boolean;localReady?:boolean;waiting?:boolean;onLocalChange?:(value:boolean)=>void}){
 const [open,setOpen]=useState(false);const id=useId();const anchor=useRef<HTMLDivElement>(null);const trigger=useRef<HTMLButtonElement>(null);
 const close=()=>{setOpen(false);trigger.current?.focus();};useDismiss(open,anchor,close);
 useEffect(()=>{if(open)(coding?anchor.current?.querySelector<HTMLElement>('.approval-popover [role="radio"][aria-checked="true"]:not(:disabled)'):anchor.current?.querySelector<HTMLElement>('.approval-popover input:not(:disabled)'))?.focus();if(open&&!coding&&!localReady)anchor.current?.querySelector<HTMLButtonElement>('.approval-close')?.focus();},[open]);
 useEffect(()=>{if(disabled)setOpen(false);},[disabled]);
 const choices:Review[]=['auto_review','none'];
 const scope=waiting?t.unifiedWaiting:local?t.unifiedLocalPolicy:coding?reviewLabel(t,value):t.unifiedNotApplicable;
 return <div className="approval-anchor" ref={anchor} onBlur={e=>{if(open&&!e.currentTarget.contains(e.relatedTarget as Node))setOpen(false);}} onKeyDown={e=>{
  if(!open)return;
  if(e.key==='Tab'){
   const items=Array.from(anchor.current?.querySelectorAll<HTMLElement>('.approval-popover button:not(:disabled), .approval-popover input:not(:disabled)')||[]).filter(el=>el.tabIndex>=0);
   if(e.shiftKey&&document.activeElement===items[0]||!e.shiftKey&&document.activeElement===items.at(-1)){
    e.preventDefault();close();const next=e.shiftKey?anchor.current?.closest('form')?.querySelector<HTMLTextAreaElement>('textarea'):anchor.current?.parentElement?.querySelector<HTMLButtonElement>('.model-actions button');next?.focus();
   }
  }
 }}>
 <button type="button" className="approval-trigger" ref={trigger} disabled={disabled} aria-label={t.approvalExplain} aria-expanded={open} aria-controls={id} aria-haspopup="dialog" onClick={()=>setOpen(x=>!x)}>
 <span>{t.unifiedApprovalTitle} · {scope}</span>{pinned&&<small role="status">{t.approvalPinned}</small>}<span aria-hidden="true">⌄</span></button>
 {open&&<div id={id} role="dialog" aria-label={t.approvalMenu} className="approval-popover">
 <div className="approval-heading"><h3>{t.unifiedApprovalTitle}</h3><button type="button" className="approval-close icon-button" aria-label={t.close} onClick={close}>×</button></div>
 <section aria-label={t.unifiedAppActions} className="approval-section">
 <h4>{t.unifiedAppActions}</h4>
 <label className="approval-local-toggle"><span>{t.localEnable}</span><input type="checkbox" checked={local} disabled={disabled||!localReady} aria-describedby={!localReady?id+'-snapshot':undefined} onChange={e=>onLocalChange(e.target.checked)}/></label>
 {!localReady&&<p id={id+'-snapshot'}>{t.unifiedNeedSnapshot}</p>}
 <p className="approval-fixed-policy"><strong>Ask for approval</strong><span className={'approval-badge'+(local?' is-active':'')}>{local?t.approvalPlannedLocal:t.unifiedToolOff}</span></p>
 <p>{t.unifiedLocalDescription}</p><p>{t.unifiedLocalOff}</p><p className="approval-caution">{t.unifiedTrustedOnly}</p>
 </section>
 <section aria-label={t.unifiedHostedActions} className="approval-section">
 <h4>{t.unifiedHostedActions}<span className={'approval-badge'+(coding?' is-active':'')}>{coding?t.approvalPlanned:t.unifiedHostedInactive}</span></h4>
 <div role="radiogroup" aria-label={t.unifiedHostedActions} onKeyDown={e=>{
  const items=Array.from(e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="radio"]:not(:disabled)'));if(!items.length)return;
  const at=items.indexOf(document.activeElement as HTMLButtonElement);
  if(['ArrowDown','ArrowUp','ArrowLeft','ArrowRight','Home','End'].includes(e.key)){
   e.preventDefault();const next=items[e.key==='Home'?0:e.key==='End'?items.length-1:(at+(['ArrowDown','ArrowRight'].includes(e.key)?1:-1)+items.length)%items.length];
   next?.focus();next?.click();
  }
 }}>
 {choices.map(mode=><button type="button" role="radio" tabIndex={value===mode?0:-1} disabled={disabled||!coding} key={mode} aria-checked={value===mode} className="approval-choice" onClick={()=>onChange(mode)}><span aria-hidden="true">{value===mode?'◉':'○'}</span><span><strong>{reviewLabel(t,mode)}</strong>{!coding&&value===mode&&<small>{t.unifiedSavedChoice}</small>}<small>{mode==='none'?t.approvalNoneDescription:t.approvalAutoDescription}</small></span></button>)}
 </div><p>{coding?t.approvalApplies:t.unifiedHostedHint}</p><p>{t.approvalLimits}</p>
 </section><p className="approval-footer">{t.unifiedNextRun}</p>{pinned&&<p>{t.approvalPinnedNote}</p>}</div>}
 </div>;
}
function label(t:Labels,key:string){return t[key as keyof Labels]||t.approvalUnknown;}
export function ApprovalSummary({run,t,onCheck}:{run:ApprovalFields&{session_id:string|null};t:Labels;onCheck:()=>void}){
 if(run.coding_task===false&&!run.skill)return null;
 const checking=!!run.approval_generation&&run.approval_check?.generation!==run.approval_generation;
 const status=run.approval_state||'unknown';const warning=run.approval_check?.state==='unknown'||run.approval_check?.state==='failed';
 const deliveryReason=run.submission_state==='prepared'?'approvalInputNotSent':run.submission_state==='submitted'?'approvalInputSubmitted':run.submission_state==='fixture'?'approvalFixture':'approvalInputUnknown';
 return <div className={'approval-summary approval-'+status} aria-label={t.approvalMode}>
 <p role="status">{reviewLabel(t,run.approval_requested)} · {label(t,'approvalState_'+status)}</p>
 {run.approval_reason&&<p className="status">{label(t,run.approval_reason)}</p>}
 {(status==='failed'||status==='unknown'||warning)&&deliveryReason!==run.approval_reason&&<p className="status">{label(t,deliveryReason)}</p>}
 {warning&&<p role="status">{t.approvalCurrentLookup}: {label(t,run.approval_check?.reason||'approvalLookupFailed')}</p>}
 {checking&&<p role="status">{t.approvalChecking}</p>}
 {status!=='not_applicable'&&run.approval_reason!=='approvalFixture'&&run.session_id&&<button type="button" disabled={checking} onClick={onCheck}>{t.approvalRecheck}</button>}
 </div>;
}
export function ApprovalDetails({run,t}:{run:ApprovalFields;t:Labels}){
 if(run.coding_task===false&&!run.skill)return <p>{t.approvalMode}: {t.approvalState_not_applicable}</p>;
 return <div className="approval-details">
 <p>{t.approvalRequested}: <code>{run.approval_requested||t.unconfirmedOptions}</code></p>
 <p>{t.approvalConfirmed}: <code>{run.approval_evidence?.review||run.approval_confirmed||t.unconfirmedOptions}</code></p>
 <p>{t.approvalObserved}: {run.approval_evidence?.checked_at||t.unconfirmedOptions}</p>
 {run.approval_check&&<p>{t.approvalCurrentLookup}: {label(t,'approvalState_'+(run.approval_check.state==='confirmed'?'confirmed':run.approval_check.state==='failed'?'failed':'unknown'))} · {run.approval_check.checked_at}</p>}
 <p>{t.approvalDecisionUnobserved}</p></div>;
}
