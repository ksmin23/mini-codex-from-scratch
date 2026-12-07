import type en from '../i18n/locales/en.json';
export type Budget={confirmation:string;state:string;reason:string|null;cancel_state:string;deadline_at:number;run_tokens:number|null;session_tokens:number|null;consumed_cents:number|null;input_keys:string[];session_inputs?:number;limits:{run_timeout_seconds:number;approval_wait_timeout_seconds:number;run_token_limit:number};session_policy:{spend_limit_cents:number;token_limit:number;max_inputs:number}};
export function BudgetSummary({budget:b,t,remote}:{budget:Budget|null|undefined;t:typeof en;remote:string|null}){
 const label=(key:string)=>(t as Record<string,string>)[key]||key;
 const value=(n:number|null)=>n===null?t.budgetUnknown:String(n);
 return <section className="budget-card" aria-label={t.budgetTitle}>
  <details><summary>{t.budgetTitle} · {b?label('budgetConfirmation_'+b.confirmation):t.budgetDisabled}</summary>
   {b&&<><p>{t.budgetRunSeconds}: {b.limits.run_timeout_seconds}s · {t.budgetWaitSeconds}: {b.limits.approval_wait_timeout_seconds}s</p>
   <p>{t.budgetTokens}: {value(b.run_tokens)} / {b.limits.run_token_limit} · {t.budgetSessionTokenCount}: {value(b.session_tokens)} / {b.session_policy.token_limit}</p>
   <p>{t.budgetSpend}: {value(b.consumed_cents)} / {b.session_policy.spend_limit_cents} USD cents · {t.budgetInputCount}: {b.session_inputs??b.input_keys.length} / {b.session_policy.max_inputs}</p>
   <p>{t.budgetDeadline}: {new Date(b.deadline_at*1000).toLocaleString()}</p><p>{t.budgetNote}</p></>}
  </details>
  {b?.reason&&<p role="alert">{t.budgetStopReason}: {label(b.reason)} · {label('budgetCancel_'+b.cancel_state)} · {t.budgetRemoteState}: {remote||t.budgetUnknown}</p>}
 </section>;
}
