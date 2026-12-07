import {SkillSelection,type Skill} from './Skills';
import {useRef,useState} from 'react';
import type en from '../i18n/locales/en.json';
import {useDismiss} from './ux';
type Labels=typeof en;
export type MCPServer={id:string;enabled:boolean;url:string;hash:string;enabled_tools:string[]};
export type MCPSelection={revision:number;ids:string[]};
export function newerMcpSelection(current:MCPSelection|undefined,incoming:MCPSelection):MCPSelection{
 return current&&current.revision>incoming.revision?current:incoming;
}
export type MCPBinding={stop_reason?:string;observed_calls?:number;status:string;checked_at:string|null;servers:MCPServer[]};
export function MCPOptions({t,servers,selected,disabled,onChange,skills=[],skill=null,skillLocked=false,onSkillChange=()=>{},delegate=false,delegateAvailable=false,onDelegateChange=()=>{}}:{delegate?:boolean;delegateAvailable?:boolean;onDelegateChange?:(value:boolean)=>void;skills?:Skill[];skill?:Skill|null;skillLocked?:boolean;onSkillChange?:(skill:Skill|null)=>void;t:Labels;servers:MCPServer[];selected:string[];disabled:boolean;onChange:(ids:string[])=>void}){
 const [open,setOpen]=useState(false);const ref=useRef<HTMLDivElement>(null);const button=useRef<HTMLButtonElement>(null);
 const close=()=>{setOpen(false);button.current?.focus();};useDismiss(open,ref,close);
 const server=servers.find(s=>s.id==='openai_docs');
 return <div className="mcp-options" ref={ref}>
  <button type="button" ref={button} aria-expanded={open} onClick={()=>setOpen(!open)}>{t.toolsSkills}{selected.length||skill?' · '+(selected.length+(skill?1:0)):''}</button>
  {open&&<section className="mcp-popover" role="dialog" aria-label={t.toolsSkills}>
   <strong>{t.mcpReadOnly}</strong><p>{t.mcpScope}</p>
   {server?<><label><input autoFocus type="checkbox" checked={selected.includes(server.id)} disabled={disabled||skillLocked||!!skill||!server.enabled&&!selected.includes(server.id)} onChange={e=>onChange(e.target.checked?[server.id]:[])}/>OpenAI Docs</label><p>{server.enabled?t.mcpUnchecked:t.mcpUnavailable}</p></>:<p>{t.mcpNotRegistered}</p>}
   {!server&&selected.length>0&&<button disabled={disabled} onClick={()=>onChange([])}>{t.mcpRemove}</button>}
   <SkillSelection t={t} skills={skills} selected={skill} disabled={disabled} bound={skillLocked} onChange={onSkillChange}/>
   <label><input type="checkbox" checked={delegate} disabled={disabled||!delegateAvailable} onChange={e=>onDelegateChange(e.target.checked)}/>{t.delegationTitle}</label><p>{delegateAvailable?t.delegationScope:t.delegationUnavailable}</p>
   {disabled&&<p>{t.mcpLocked}</p>}<button onClick={close}>{t.close}</button>
  </section>}
 </div>;
}
export function MCPRun({binding,t}:{binding:MCPBinding|null|undefined;t:Labels}){
 if(!binding)return null;
 return <section className="mcp-run" aria-label={t.mcpRun}><strong>{t.mcpRun}</strong> · {binding.servers.length?'OpenAI Docs':t.mcpNotSelected} · {binding.status==='fixture'?t.fixture:binding.status==='confirmed'?t.mcpApplied:t.mcpUnconfirmed}
  {binding.stop_reason==='mcpCallLimit'&&<p role="alert">{t.mcpCallLimit}</p>}
  <small>{t.mcpUseEvidence}</small>
 </section>;
}
