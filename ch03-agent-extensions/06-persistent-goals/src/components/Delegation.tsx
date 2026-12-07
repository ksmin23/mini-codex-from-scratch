import type en from '../i18n/locales/en.json';
import {MarkdownAnswer} from './MarkdownAnswer';
type Child={id:string;status:string;text:string;session_id:string|null;turn_id:string|null;mcp?:{stop_reason?:string;observed_calls?:number};budget?:{reason?:string|null};activity_usage?:{values:{total_tokens?:number}}|null;delegation?:{policy_status:string;stage_started_at?:number;stage_finished_at?:number}};
export type DelegationState={role:string;profile:string;phase:string;fixture:boolean;policy_status:string;child?:Child;child_run_id:string;budget_owner:string;ledger?:{tokens:number;reserved:{inputs:number};limits:{inputs:number;tokens:number};deadline_at:number}};
export function DelegationCard({value,t,onContinue}:{value?:DelegationState|null;t:typeof en;onContinue:()=>void}){
 if(!value||value.role!=='parent')return null;
 const tr=(key:string)=>(t as Record<string,string>)[key]||t.delegationUnknown;
 return <section className="delegation-card" aria-label={t.delegationTitle}>
  <strong>{t.delegationTitle}</strong><p role="status">{tr('delegationPhase_'+value.phase)}{value.fixture?' · '+t.fixture:''}</p>
  <small>{t.delegationScope}</small>
  {value.child?.delegation?.stage_started_at&&value.child.delegation.stage_finished_at&&<p>{t.delegationLatency}: {(value.child.delegation.stage_finished_at-value.child.delegation.stage_started_at).toFixed(1)}s</p>}
  {value.child&&<p>{t.delegationChild}: {tr(value.child.status)} · {t.delegationUsage}: {value.child.activity_usage?.values.total_tokens??t.unconfirmedOptions}</p>}
  {value.phase==='awaiting_continue'&&<button onClick={onContinue}>{t.delegationContinue}</button>}
  {value.child?.mcp?.stop_reason==='mcpCallLimit'&&<p role="alert">{t.mcpCallLimit}</p>}
  {value.child?.budget?.reason&&<p role="alert">{tr(value.child.budget.reason)}</p>}
  {value.ledger&&<p>{t.delegationTotal}: {value.ledger.tokens} / {value.ledger.limits.tokens} · {t.delegationInputs}: {value.ledger.reserved.inputs} / {value.ledger.limits.inputs}</p>}
  <details><summary>{t.delegationDetails}</summary><p>{t.delegationAppManaged} · {value.profile}</p><p>{t.delegationPolicyStatus}: {value.child?.delegation?.policy_status==='fixture'?t.fixture:value.child?.delegation?.policy_status==='confirmed'?t.mcpApplied:t.unconfirmedOptions}</p>
   <p>{t.delegationParentPolicy}: {value.policy_status==='fixture'?t.fixture:value.policy_status==='confirmed'?t.mcpApplied:t.unconfirmedOptions}</p><p>{t.delegationChild}: <code>{value.child_run_id}</code></p><p>{t.sessionId}: <code>{value.child?.session_id||t.unconfirmedOptions}</code></p><p>{t.delegationTurn}: <code>{value.child?.turn_id||t.unconfirmedOptions}</code></p><p>{t.delegationBudgetOwner}: <code>{value.budget_owner}</code></p>
   {value.child?.text&&<><h4>{t.delegationSource}</h4><MarkdownAnswer text={value.child.text} linkErrorLabel={t.linkFailed}/></>}
  </details>
 </section>;
}
