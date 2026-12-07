import type en from '../i18n/locales/en.json';
import {ApprovalSummary,type ApprovalFields} from './Approval';
export type Skill={id:string;name:string;description?:string;bundle_hash:string;zip_sha256:string;available?:boolean;manifest:{path:string;size:number;sha256:string}[]};
export type SkillRequest={id:string;bundle_hash:string;revision:number};
export type SkillSelectionState={revision:number;skill:Skill|null};
export function newerSkillSelection(current:SkillSelectionState|undefined,incoming:SkillSelectionState){return current&&current.revision>incoming.revision?current:incoming;}
type T=typeof en;
export function SkillSelection({t,skills,selected,disabled,bound,onChange}:{t:T;skills:Skill[];selected:Skill|null;disabled:boolean;bound:boolean;onChange:(skill:Skill|null)=>void}){
 const registered=skills[0];const skill=selected||registered;
 return <section className="skill-selection"><strong>Skills</strong><p>{t.skillScope}</p>{skill?<><label><input type="checkbox" checked={!!selected} disabled={disabled||bound||!registered?.available&&!selected} onChange={e=>onChange(e.target.checked?registered:null)}/>docs-research</label><p>{registered?.available?(bound?t.skillBound:t.skillAvailable):t.skillUnavailable}</p>{selected&&<><small>{selected.bundle_hash.slice(0,12)} · {selected.manifest?.map(f=>f.path).join(', ')}</small><p>{t.skillHostedNotice}</p>{registered?.bundle_hash!==selected.bundle_hash&&<p>{t.skillVersionChanged}</p>}</>}</>:<p>{t.skillNotRegistered}</p>}{bound&&<p>{t.skillLocked}</p>}</section>;
}
export function SkillRun({run,t,onResume,onCheck}:{run:ApprovalFields & {id:string;session_id:string|null;status:string;skill?:Skill|null;skill_state?:string;skill_read?:{fixture?:boolean}|null};onCheck:()=>void;t:T;onResume:()=>void}){
 if(!run.skill)return null;
 return <section className="skill-run"><strong>Skill · {run.skill.name}</strong><p>{t.skillVersion}: {run.skill.bundle_hash.slice(0,12)} · {t.skillInstall}: {run.skill_state}</p><p>{run.skill_read?(run.skill_read.fixture?t.skillFixtureRead:t.skillReadObserved):t.skillReadUnconfirmed}</p><small>{t.skillHashScope}</small><ApprovalSummary run={run} t={t} onCheck={onCheck}/>{run.skill_state==='ready_to_resume'&&run.status==='unknown'&&<button onClick={onResume}>{t.skillResume}</button>}</section>;
}
