import {useEffect,useState} from 'react';
import type en from '../i18n/locales/en.json';
import {Dialog} from './ux';
import {currentGoalDecision,goalHistoryConflict} from '../goal-decision';
import {MarkdownAnswer} from './MarkdownAnswer';
type Limits={steps:number;inputs:number;sessions:number;tokens:number;seconds:number;reads:number;subscriptions:number};
type Decision={version:number;valid:boolean;origin:string;summary:string;next_action:string;expected_outcome:string;proposed_status:string;source_run_id:string};
type Goal={auto_followup?:{state:string;max_followups:number;reservation:{id:string}|null;run_id?:string;reason?:string};id:string;objective:string;completion_criteria:string;constraints:string;state:string;reason:string|null;revision:number;recovery_state:string;limits:Limits;reserved:{steps:number;inputs:number;sessions:number};tokens:number;reads:number;deadline_at:number;decisions:Decision[];steps:{id:string;run_id:string;intent:{state:string;terminal:boolean;usage_known:boolean;remote_ref:string|null;turn_id:string|null}}[]};
type Data={goals:Goal[];automatic_dispatch:false;fixture_auto_followup?:boolean;validation_auto_followup?:boolean;defaults:Limits;fixture:boolean};
const API='http://127.0.0.1:8765/api';
export function Goals({cid,empty,t,onManaged}:{cid:string;empty:boolean;t:typeof en;onManaged:(value:boolean)=>void}){
 const [data,setData]=useState<Data|null>(null),[open,setOpen]=useState(false),[editing,setEditing]=useState<Goal|null>(null),[busy,setBusy]=useState(false),[offline,setOffline]=useState(false),[error,setError]=useState('');
 const [budgetGoal,setBudgetGoal]=useState<Goal|null>(null),[budgetTokens,setBudgetTokens]=useState(120000);
 const [draftGoal,setDraftGoal]=useState<Goal|null>(null);
 const [objective,setObjective]=useState(''),[criteria,setCriteria]=useState(''),[constraints,setConstraints]=useState(''),[seconds,setSeconds]=useState(600),[steps,setSteps]=useState(2),[complete,setComplete]=useState(false);
 const tr=(key:string)=>(t as Record<string,string>)[key]||key;
 useEffect(()=>{let dead=false,loading=false;setData(null);onManaged(false);const load=async()=>{if(loading)return;loading=true;try{const r=await fetch(API+'/conversations/'+cid+'/goals');if(!r.ok)throw Error();const next:Data=await r.json();if(!dead){setData(previous=>previous?.goals[0]&&next.goals[0]&&previous.goals[0].revision>next.goals[0].revision?previous:next);setOffline(false);onManaged(next.goals.some(g=>!['completed','cancelled','failed'].includes(g.state)));}}catch{if(!dead)setOffline(true);}finally{loading=false;}};void load();const timer=setInterval(load,750);return()=>{dead=true;clearInterval(timer);};},[cid]);
 async function send(path:string,body:object){setBusy(true);setError('');try{const r=await fetch(API+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,request_id:crypto.randomUUID()})});const next=await r.json();if(!r.ok)throw Error(next.error);setOpen(false);setEditing(null);const refreshed=await fetch(API+'/conversations/'+cid+'/goals');setData(await refreshed.json());}catch(e){setError(e instanceof Error?e.message:'connectionFailed');}finally{setBusy(false);}}
 const action=(g:Goal,name:string,extra={})=>send('/goals/'+g.id+'/actions',{action:name,expected_revision:g.revision,decision_version:currentGoalDecision(g)?.version,...extra});
 const button=(g:Goal,name:string,disabled=false)=><button type="button" disabled={busy||offline||disabled} onClick={()=>void action(g,name)}>{tr('goal_'+name)}</button>;
 return <section className="goal-card" aria-label={t.goalTitle}>
  <div className="goal-heading"><h2>{t.goalTitle}</h2><span>{t.goalManual}</span>{data?.fixture&&<span className="foundation-fixture">{t.foundationFixture}</span>}</div>
  {offline&&<p role="status">{t.foundationOffline}</p>}{error&&<p role="alert">{tr(error)}</p>}
  {empty&&data&&!data.goals.length&&<button disabled={busy||offline} onClick={()=>{setDraftGoal(null);setObjective('');setCriteria('');setConstraints('');setOpen(true);}}>{t.goalNew}</button>}
  {data?.goals.map(g=>{const d=currentGoalDecision(g),conflict=g.reason==='goalHistoryConflict'||goalHistoryConflict(g),pending=conflict||g.steps.some(s=>!s.intent.terminal||['prepared','submitting','unknown'].includes(s.intent.state)),missing=g.steps.some(s=>!s.intent.usage_known),terminal=['completed','cancelled','failed'].includes(g.state),budget=g.tokens>=g.limits.tokens||g.reserved.steps>=g.limits.steps||Date.now()/1000>=g.deadline_at||g.reads>=g.limits.reads-8;
   const auto=g.auto_followup;
   const revocable=!!auto&&['armed','reserved','consumed'].includes(auto.state)&&!terminal;
   const canAllow=!auto&&g.state==='awaiting_user'&&g.recovery_state==='current'&&g.steps.length===1
     &&d?.valid&&d.origin==='model'&&d.proposed_status==='continue'&&!pending&&!missing&&!budget;
   return <article key={g.id} data-goal-id={g.id}>
    <h3>{g.objective}</h3><p role="status">{tr('foundationState_'+g.state)} · {t.goalStep} {g.reserved.steps}/{g.limits.steps}</p>
    {g.reason&&<p>{tr(g.reason)}</p>}{conflict&&g.reason!=='goalHistoryConflict'&&<p>{t.goalHistoryConflict}</p>}{g.recovery_state==='restart_review'&&<p>{t.goalRecovered}</p>}
    <p>{t.foundationInputs}: {g.reserved.inputs}/{g.limits.inputs} · {t.foundationTokens}: {missing?t.goalUsagePending:g.tokens.toLocaleString()}/{g.limits.tokens.toLocaleString()}</p>
    {(data.fixture_auto_followup||data.validation_auto_followup)&&<div aria-label={data.validation_auto_followup?t.goalAutoValidation:t.goalAutoFixture}>
      <p>{data.validation_auto_followup?t.goalAutoValidation:t.goalAutoFixture} · {auto?tr('goalAutoState_'+auto.state):t.goalAutoState_off}{revocable&&' · '+t.goalAutoRemaining}</p>
      {canAllow&&<button type="button" disabled={busy||offline} onClick={()=>void action(g,'fixture_auto_allow',{user_opt_in:true})}>{t.goal_fixture_auto_allow}</button>}
      {revocable&&button(g,'fixture_auto_revoke')}
    </div>}
    {d&&<div className="goal-proposal"><MarkdownAnswer text={d.summary} linkErrorLabel={t.connectionFailed}/><p>{d.next_action}</p><p className="muted">{d.expected_outcome}</p><a href={'#run-'+d.source_run_id}>{t.foundationSource} · v{d.version} · {d.origin}</a></div>}
    <div className="foundation-actions">
     {g.state==='draft'&&<>{button(g,'start')}<button disabled={busy||offline} onClick={()=>{setDraftGoal(g);setSeconds(g.limits.seconds);setSteps(g.limits.steps);setObjective(g.objective);setCriteria(g.completion_criteria);setConstraints(g.constraints);setOpen(true);}}>{t.goalEditDraft}</button></>}
     {g.reason==='goalNotSubmitted'&&button(g,'retry_prepared')}
     {!terminal&&g.state!=='draft'&&<>{button(g,'continue',pending||missing||budget||!d?.valid||d.proposed_status!=='continue')}{button(g,'pause')}
      {button(g,'confirm_complete',pending||missing||!d?.valid||d.proposed_status!=='review_complete')}
      <button disabled={busy||offline||pending||missing||!d} onClick={()=>{setEditing(g);setObjective(d?.next_action||'');setCriteria(d?.expected_outcome||'');setComplete(false);}}>{t.goal_revise_proposal}</button></>}
     {!terminal&&button(g,'cancel')}
     {['paused_user','paused_budget'].includes(g.state)&&<button disabled={busy||offline||pending} onClick={()=>{setBudgetGoal(g);setBudgetTokens(g.limits.tokens);setSeconds(g.limits.seconds);setSteps(g.limits.steps);}}>{t.goalUpdateLimits}</button>}
    </div>
    <details><summary>{t.goalDetails}</summary><p>{g.completion_criteria}</p><p>{g.constraints}</p><p>{t.foundationDeadline}: {new Date(g.deadline_at*1000).toLocaleString()}</p><p>{t.goalReads}: {g.reads}/{g.limits.reads} · {t.foundationRevision} {g.revision}</p>{g.steps.map(s=><p key={s.id}><a href={'#run-'+s.run_id}>{s.run_id.slice(0,8)}</a> · {s.intent.state} · {s.intent.remote_ref} · {s.intent.turn_id} · {s.intent.usage_known?t.goalUsageKnown:t.goalUsagePending}</p>)}</details>
   </article>;
  })}
  {budgetGoal&&<Dialog title={t.goalUpdateLimits} closeLabel={t.cancel} busy={busy} onClose={()=>setBudgetGoal(null)}><form onSubmit={e=>{e.preventDefault();void action(budgetGoal,'update_limits',{limits:{...budgetGoal.limits,tokens:budgetTokens,seconds,steps,inputs:steps}}).then(()=>setBudgetGoal(null));}}><p>{t.goalLimitNotice}</p><label>{t.foundationTokens}<input data-autofocus type="number" min={1} max={120000} value={budgetTokens} onChange={e=>setBudgetTokens(+e.target.value)}/></label><label>{t.goalSeconds}<input disabled={!!draftGoal&&open} type="number" min={1} max={600} value={seconds} onChange={e=>setSeconds(+e.target.value)}/></label><label>{t.goalMaxSteps}<input disabled={!!draftGoal&&open} type="number" min={1} max={2} value={steps} onChange={e=>setSteps(+e.target.value)}/></label><button disabled={busy} type="submit">{t.goalConfirmLimits}</button></form></Dialog>}
  {(open||editing)&&<Dialog key={draftGoal?'draft-'+draftGoal.id:editing?'proposal-'+editing.id:'create'} title={editing?t.goal_revise_proposal:t.goalNew} closeLabel={t.cancel} busy={busy} onClose={()=>{setOpen(false);setEditing(null);}}><form onSubmit={e=>{e.preventDefault();if(editing){void action(editing,'revise_proposal',{proposal:{summary:currentGoalDecision(editing)?.summary||criteria,proposed_status:complete?'review_complete':'continue',next_action:complete?'':objective,expected_outcome:criteria}});}else if(draftGoal){void action(draftGoal,'update_draft',{objective,completion_criteria:criteria,constraints}).then(()=>setDraftGoal(null));}else{void send('/conversations/'+cid+'/goals',{objective,completion_criteria:criteria,constraints,mode:'manual',limits:{...data!.defaults,seconds,steps,inputs:steps}});}}}>
   <p>{t.goalScope}</p><label>{editing?t.goalNext:t.goalObjective}<textarea aria-label={editing?t.goalNext:t.goalObjective} data-autofocus required={!complete} value={objective} maxLength={4000} onChange={e=>setObjective(e.target.value)}/></label><label>{editing?t.goalExpected:t.goalCriteria}<textarea aria-label={editing?t.goalExpected:t.goalCriteria} required value={criteria} maxLength={4000} onChange={e=>setCriteria(e.target.value)}/></label>
   {!editing?<><label>{t.goalConstraints}<textarea aria-label={t.goalConstraints} required value={constraints} maxLength={4000} onChange={e=>setConstraints(e.target.value)}/></label><label>{t.goalSeconds}<input disabled={!!draftGoal&&open} type="number" min={1} max={600} value={seconds} onChange={e=>setSeconds(+e.target.value)}/></label><label>{t.goalMaxSteps}<input disabled={!!draftGoal&&open} type="number" min={1} max={2} value={steps} onChange={e=>setSteps(+e.target.value)}/></label><p>{t.goalManual}</p></>:<label><input type="checkbox" checked={complete} onChange={e=>setComplete(e.target.checked)}/>{t.goal_confirm_complete}</label>}
   <div className="dialog-actions"><button type="button" disabled={busy} onClick={()=>{setOpen(false);setEditing(null);}}>{t.cancel}</button><button type="submit" disabled={busy||offline}>{editing?t.goalSaveProposal:t.goalSave}</button></div>
  </form></Dialog>}
 </section>;
}
