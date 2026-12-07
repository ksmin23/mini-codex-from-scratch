import {MarkdownAnswer} from './MarkdownAnswer';
import type en from '../i18n/locales/en.json';
type Labels=typeof en;
export type WorkItem={id:string;item_id:string;turn_id:string;kind:string;status:string;observed_at:string;last_observed_at:string;time_source:string;source:string;command?:string;output?:string;error?:string;sources?:string[];server_label?:string;output_truncated?:boolean;empty_result?:boolean|null;error_code?:string;name?:string;exit_code?:number;duration_ms?:number;event_ids:string[]};
export type WorkRun={session_id?:string|null;turn_id?:string|null;settings_status?:string;id:string;events:WorkItem[];progress_state:string;progress_truncated:boolean;activity_usage:{values:Record<string,number>;source:string;observed_at:string}|null;status:string};
type Instruction={intent:string;id:string;text:string;intended_run_id:string;actual_run_id:string|null;delivery_state:string;created_at?:string|null;delivery_checked_at?:string|null};
export function WorkProgress({run,t,messages,onRefresh}:{run:WorkRun;t:Labels;messages:Instruction[];onRefresh:()=>void}){
 const status=(value:string)=>value==='in_progress'?t.running:value==='incomplete'?t.workIncomplete:t[value as keyof Labels]||value;
 const instructions=messages.filter(m=>m.intent==='steering'&&(m.actual_run_id===run.id||(!m.actual_run_id&&m.intended_run_id===run.id)));
 return <details className="work-progress"><summary>{t.workProgress} ({run.events.length})</summary>
  <p className="status">{t.workTimePolicy}</p><p className="status">{t.workSource}: {run.progress_state==='fixture'?t.fixture:run.progress_state==='reconciled'?t.workReconciled:run.progress_state==='streaming'?t.workStreaming:run.progress_state==='refreshing'?t.connecting:run.progress_state==='partial'?t.workPartial:t.workUnavailable}</p>
  {run.progress_truncated&&<p role="alert">{t.workTruncated}</p>}
  {!run.events.length&&<p>{t.workEmpty}</p>}
  <ol>{run.events.map(item=><li key={item.id} data-progress-id={item.id}>
   <div><strong>{item.name|| (item.kind==='command_execution'?t.workCommand:item.kind==='web_search_call'?t.workSearch:item.kind)}</strong> · <span>{status(item.status)}</span></div>
   {item.server_label&&<small>{item.server_label}</small>}{item.error&&<p role="alert">{t[item.error_code as keyof Labels]||t.mcpFailureUnknown}: {item.error}</p>}{item.empty_result===true&&<p>{t.mcpEmptyResult}</p>}{item.output_truncated&&<p>{t.mcpOutputTruncated}</p>}{!!item.sources?.length&&<nav aria-label={t.mcpSources}><MarkdownAnswer text={item.sources.map((url,i)=>`[${t.mcpSources} ${i+1}](${url.replaceAll('(','%28').replaceAll(')','%29')})`).join('\n\n')} linkErrorLabel={t.linkFailed}/></nav>}
   <small><time dateTime={item.observed_at}>{item.observed_at}</time> · {item.time_source==='history_retrieval'?t.workRecoveredTime:t.workReceiptTime} · {item.source}</small>
   {(item.command||item.output)&&<details><summary>{t.workDetails}</summary>{item.command&&<pre><code>{item.command}</code></pre>}{item.exit_code!==undefined&&<p>{t.workExitCode}: {item.exit_code}</p>}{item.duration_ms!==undefined&&<p>{t.workDuration}: {item.duration_ms} ms</p>}{item.output&&<pre>{item.output}</pre>}</details>}
  </li>)}</ol>
  {instructions.length>0&&<section aria-label={t.workInstructions}><h4>{t.workInstructions}</h4>{instructions.map(m=><p key={m.id} className="status">{m.text}<br/>{t.workSubmitted}: {m.created_at||t.workUnknownTime}<br/>{t.workConfirmed}: {m.delivery_checked_at||t.workUnknownTime} · {t[('delivery_'+m.delivery_state)as keyof Labels]||m.delivery_state}<br/>{t.workCausality}</p>)}</section>}
  <p className="status">{t.workUsage}: {run.activity_usage?Object.entries(run.activity_usage.values).map(([key,value])=>`${key}: ${value}`).join(' · '):t.unconfirmedOptions}</p>
  {run.activity_usage&&<p className="status">{run.activity_usage.source} · {run.activity_usage.observed_at} · {t.workUsagePolicy}</p>}
  <p className="status">{t.compactionOccurrence}</p>
  {run.progress_state!=='fixture'&&run.settings_status!=='fixture'&&run.session_id&&run.turn_id&&['completed','failed','cancelled','unknown','waiting_action'].includes(run.status)&&<button type="button" disabled={run.progress_state==='refreshing'} onClick={onRefresh}>{t.workRefresh}</button>}
 </details>;
}
