import { useEffect, useRef, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import en from './i18n/locales/en.json';
import ko from './i18n/locales/ko.json';
import './style.css';
import {DelegationCard,type DelegationState} from './components/Delegation';
import {Goals} from './components/Goals';
import {FoundationCard} from './components/Foundation';
import { MarkdownAnswer } from './components/MarkdownAnswer';
import { Sidebar, type Summary, type Workspace } from './components/Sidebar';
import { ExecutionOptions, type Options } from './components/ExecutionOptions';
import { ProjectDialog, RejectedRequest } from './components/ProjectDialog';
import { AttachmentComposer, ArtifactPanel, readAttachments, type Attachment, type Artifact } from './components/Documents';
import { Dialog } from './components/ux';
import {SnapshotRun,SnapshotChoice,type SnapshotFields} from './components/SnapshotEnvironment';
import {FolderDialog,FileReviewDialog} from './components/ProjectWorkspace';
import {ApprovalIndicator,ApprovalSummary,ApprovalDetails,type ApprovalFields,type Review} from './components/Approval';
import {BudgetSummary,type Budget} from './components/Budget';
import {LocalActions,type LocalAction} from './components/LocalActions';
import {LocalPatch} from './components/LocalPatch';
import {SkillRun,newerSkillSelection,type SkillSelectionState,type Skill,type SkillRequest} from './components/Skills';
import {MCPOptions,MCPRun,newerMcpSelection,type MCPSelection,type MCPServer,type MCPBinding} from './components/MCP';
import { WorkProgress, type WorkRun } from './components/WorkProgress';

type Status = 'queued' | 'running' | 'cancelling' | 'completed' | 'failed' | 'cancelled' | 'unknown' | 'waiting_action';
type Run = {goal_id?:string|null;goal_step_id?:string|null;delegation?:DelegationState|null;skill?:Skill|null;skill_state?:string;skill_read?:{fixture?:boolean}|null;mcp?:MCPBinding|null;mcp_selection?:string[]} & WorkRun & SnapshotFields & ApprovalFields & { budget?:Budget|null; local_tools?:boolean;local_actions?:LocalAction[]; coding_state:string; approval_requested:string|null; approval_confirmed:string|null; coding_report:{before:{exit_code:number;tests_run:number};after:{exit_code:number;tests_run:number};changes:{path:string}[]}|null; attachments:Attachment[]; artifacts:Artifact[]; artifact_state:string; artifact_error:string|null; environment_type:string; previous_session_id:string|null; id: string; request_id: string; prompt: string; text: string; status: Status;
  error: string | null; cancel_requested: boolean; session_id: string | null; turn_id: string | null;
  settings: Options & { compaction_async?: boolean }; confirmed_settings: (Options & { compaction_async?: boolean | null }) | null; settings_status: string; last_confirmed_status: string | null; last_checked_at: string | null; recovery_state: string };
type SteeringMessage = { intent: string; id: string; text: string; intended_run_id: string; actual_run_id: string | null;
  actual_turn_id: string | null; created_at?:string|null; delivery_checked_at?:string|null; delivery_state: string; incorporation_state: string; error: string | null; submission_key: string };
type SteeringPending = { cid: string; run_id: string; text: string; submission_key: string; session_id: string; turn_id: string };
function readSteering(id = localStorage.getItem('mini-codex-conversation')): SteeringPending | null {
  try { return JSON.parse(localStorage.getItem('mini-codex-steering-' + id) || 'null'); } catch { return null; }
}
type Conversation = Summary & { skill_selection?:Skill|null;mcp_selection?:string[]; revision: number; runs: Run[]; messages: SteeringMessage[]; storage_error: boolean };
type Health = { skills?:Skill[];workspace_fixture_picker?:boolean; mode: 'fixture' | 'agents'; settings: Options & { mcp_servers?:MCPServer[];request_timeout_seconds: number }; error: string | null;
  capabilities: Record<string, { reasoning_efforts: (string | null)[]; service_tiers: string[] }> };
type Pending = { delegate?:boolean;skill?:SkillRequest|null;mcp_ids?:string[]; local_tools?:boolean;review?:Review;coding_task?:boolean; conversation: string; prompt: string; request_id: string; options?: Options; attachment_ids?:string[]; snapshot_id?:string|null };
const API = 'http://127.0.0.1:8765/api';
const active = (run: Run) => ['queued', 'running', 'cancelling', 'unknown', 'waiting_action'].includes(run.status);
const CONVERSATION_KEY = 'mini-codex-conversation';
const PENDING_KEY = 'mini-codex-pending';
function readPending(): Pending | null {
  try { return JSON.parse(localStorage.getItem(PENDING_KEY) || 'null'); } catch { return null; }
}
async function request(path: string, body?: object) {
  const response = await fetch(API + path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new RejectedRequest(data.error || 'runFailed');
  return data;
}
function App() {
  const [language, setLanguage] = useState<'en' | 'ko'>(() => {
    const saved = localStorage.getItem('mini-codex-language');
    return saved === 'ko' || saved === 'en' ? saved : navigator.language.startsWith('ko') ? 'ko' : 'en';
  });
  const [cid, setCid] = useState<string | null>(() => localStorage.getItem(CONVERSATION_KEY));
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [options, setOptions] = useState<Options | null>(() => readPending()?.options || null);
  const [draft, setDraft] = useState(() => readSteering()?.text || readPending()?.prompt || localStorage.getItem('mini-codex-draft-' + localStorage.getItem(CONVERSATION_KEY)) || '');
  const [attachments,setAttachments]=useState<Attachment[]>(()=>readAttachments(localStorage.getItem(CONVERSATION_KEY)));
  const [uploading,setUploading]=useState(false);
  const [opened,setOpened]=useState<{rid:string;aid:string}|null>(()=>{try{return JSON.parse(localStorage.getItem('mini-codex-artifact-open-'+localStorage.getItem(CONVERSATION_KEY))||'null');}catch{return null;}});
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [review,setReview]=useState<Review>('auto_review');
  const [localTools,setLocalTools]=useState(()=>readPending()?.local_tools||false);
  const [skill,setSkill]=useState<Skill|null>(null);
  const skillSelecting=useRef(false);
  const skillSnapshots=useRef<Record<string,SkillSelectionState>>({});
  const [delegate,setDelegate]=useState(false);
  const [goalManaged,setGoalManaged]=useState(false);
  const mcpSelecting=useRef(false);
  const mcpSnapshots=useRef<Record<string,MCPSelection>>({});
  const [mcpIds,setMcpIds]=useState<string[]>(()=>readPending()?.mcp_ids||[]);
  const [codingTask,setCodingTask]=useState(()=>readPending()?.coding_task||false);
  const [snapshotChoice,setSnapshotChoice]=useState<string|null>(()=>readPending()?.snapshot_id||null);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [projectOpen, setProjectOpen] = useState(false);
  const [folderPanel,setFolderPanel]=useState<{id:string;disconnect?:boolean}|null>(null);
  const [reviewProject,setReviewProject]=useState<string|null>(null);
  const [followupConfirm, setFollowupConfirm] = useState(false);
  const [pendingNavigation, setPendingNavigation] = useState<{ kind: 'create' } | { kind: 'navigate'; pid: string | null; id: string | null } | null>(null);
  const [loadingWorkspace, setLoadingWorkspace] = useState(true);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState('');
  const [posting, setPosting] = useState(false);
  const [connected, setConnected] = useState(false);
  const [checking, setChecking] = useState(!!cid);
  const [retry, setRetry] = useState(0);
  const submitting = useRef(false);
  const t = language === 'ko' ? ko : en;
  const tr = (key: string) => t[key as keyof typeof t] || t.runFailed;
  const selected = options || (health ? { model: health.settings.model, model_reasoning_effort: health.settings.model_reasoning_effort, service_tier: health.settings.service_tier } : null);
  const pendingInput = readPending();
  const retryingPending = pendingInput?.conversation === cid && pendingInput?.prompt === draft.trim();
  const unresolved = (m: SteeringMessage) => m.intent === 'steering' && (['prepared','sending','unknown'].includes(m.delivery_state) || (m.delivery_state === 'accepted' && !m.actual_turn_id));
  const target = conversation?.runs.find(r => active(r) || conversation.messages.some(m => m.intended_run_id === r.id && unresolved(m)));
  const running = !!target;
  const steeringRows = conversation?.messages.filter(m => m.intended_run_id === target?.id && m.intent === 'steering') || [];
  const steeringBlocked = steeringRows.some(unresolved);
  const localSteering = readSteering(cid);
  const followupReady = !running && !!localSteering && conversation?.id === cid && connected && !checking && !posting && conversation.runs.some(r => r.id === localSteering.run_id && ['completed','failed','cancelled'].includes(r.status));
  const canSteer = !!target && !target.goal_id && !target.delegation && !target.skill && !target.local_tools && (!target.coding_task || target.snapshot_transfer==='installed' && (target.approval_state==='confirmed' || target.settings_status==='fixture')) && target.status === 'running' && !target.cancel_requested && !!target.session_id && !!target.turn_id && !steeringBlocked;
  useEffect(()=>{localStorage.setItem('mini-codex-attachments-'+(cid||'new'),JSON.stringify(attachments));},[attachments,cid]);
  useEffect(()=>{if(cid){if(opened)localStorage.setItem('mini-codex-artifact-open-'+cid,JSON.stringify(opened));else localStorage.removeItem('mini-codex-artifact-open-'+cid);}},[opened,cid]);
  const artifacts=conversation?.runs.flatMap(r=>r.artifacts.map(a=>({rid:r.id,artifact:a})))||[];
  async function refreshWorkspace() {
    const data: Workspace = await request('/workspace'); setWorkspace(data); return data;
  }
  useEffect(() => {
    let disposed = false;
    request('/workspace').then((data: Workspace) => {
      if (disposed) return;
      setWorkspace(data);
      const cached = localStorage.getItem(CONVERSATION_KEY);
      const known = data.conversations.find(c => c.id === cached);
      const id = cached || data.selection.conversation_id;
      setProjectId(known?.project_id ?? data.selection.project_id);
      setCid(id);
      if (id) localStorage.setItem(CONVERSATION_KEY, id);
    }).catch(e => { if (!disposed && e.message !== 'configInvalid') setError('storageFailed'); })
      .finally(() => { if (!disposed) setLoadingWorkspace(false); });
    return () => { disposed = true; };
  }, [retry]);
  useEffect(() => {
    document.documentElement.lang = language;
    localStorage.setItem('mini-codex-language', language);
  }, [language]);
  useEffect(() => {
    let disposed = false;
    setHealth(null);
    fetch(API + '/health').then(r => r.json()).then(data => {
      if (!disposed) setHealth(data);
    }).catch(() => { if (!disposed) setError('connectionFailed'); });
    return () => { disposed = true; };
  }, [retry]);
  useEffect(() => {
    setConnected(false);
    if (!cid) { setChecking(false); return; }
    let disposed = false;
    let stream: EventSource | undefined;
    setChecking(true);
    const apply = (snapshot: Conversation) => {
      if (disposed) return;
      setConversation(previous => previous?.id === snapshot.id && previous.revision > snapshot.revision ? previous : snapshot);
      const latestSkill=newerSkillSelection(skillSnapshots.current[snapshot.id],{revision:snapshot.revision,skill:snapshot.skill_selection||null});skillSnapshots.current[snapshot.id]=latestSkill;
      if(!skillSelecting.current)setSkill(latestSkill.skill);
      const mcp=rememberMcp(snapshot);
      if(!mcpSelecting.current)setMcpIds(readPending()?.conversation===cid?readPending()?.mcp_ids||[]:mcp.ids);
      if (snapshot.storage_error) setError('storageFailed');
      setWorkspace(current => current ? { ...current, conversations: current.conversations.map(c => c.id === snapshot.id ? { ...c, title: snapshot.title, updated_at: snapshot.updated_at } : c).sort((a, b) => b.updated_at.localeCompare(a.updated_at)) } : current);
      const steering = readSteering();
      if (steering?.cid === cid && snapshot.messages.some(m => m.submission_key === steering.submission_key)) {
        localStorage.removeItem('mini-codex-steering-' + cid);
        setFollowupConfirm(false);
        localStorage.removeItem('mini-codex-draft-' + cid);
        setDraft(current => current === steering.text ? '' : current);
      }
      const pending = readPending();
      if (pending?.conversation === cid && snapshot.runs.some(r => r.request_id === pending.request_id)) {
        setDelegate(false);
    localStorage.removeItem(PENDING_KEY);
        setAttachments(current=>current.filter(f=>!pending.attachment_ids?.includes(f.id)));
        localStorage.removeItem('mini-codex-attachments-new');
        localStorage.removeItem('mini-codex-draft-' + cid);
        setDraft(current => current === pending.prompt ? '' : current);
      }
    };
    request('/conversations/' + cid).then(snapshot => {
      if (disposed) return;
      apply(snapshot); setChecking(false);
      // A successful subscription lookup must not erase a concurrent submission error.
      setError(current => ['connectionFailed', 'conversationMissing'].includes(current) ? '' : current);
      stream = new EventSource(API + '/conversations/' + cid + '/events');
      stream.onmessage = event => { if (!disposed) { apply(JSON.parse(event.data)); setConnected(true); } };
      stream.onerror = () => {
        if (disposed) return;
        setConnected(false);
        request('/conversations/' + cid).catch(e => {
          if (!disposed && e.message === 'conversationMissing') {
            stream?.close(); setConversation(null); setError('conversationMissing');
          }
        });
      };
    }).catch(e => { if (!disposed) { setChecking(false); setError(e instanceof TypeError ? 'connectionFailed' : e.message); } });
    return () => { disposed = true; stream?.close(); };
  }, [cid, retry]);

  function useFollowupDraft() {
    const saved = readSteering(cid);
    if (!saved || !followupReady) { setFollowupConfirm(false); return; }
    try {
      // Preserve the original uncertain key/target. Conversion never sends input.
      localStorage.setItem('mini-codex-steering-archive-' + cid + '-' + saved.submission_key,
        JSON.stringify({ ...saved, converted_at: new Date().toISOString(), intent: 'followup_draft' }));
      const nextDraft = draft || saved.text;
      localStorage.setItem('mini-codex-draft-' + cid, nextDraft);
      localStorage.removeItem('mini-codex-steering-' + cid);
      setDraft(nextDraft); setError(''); setFollowupConfirm(false);
    } catch { setError('storageFailed'); }
  }
  async function sendSteering() {
    const saved = readSteering();
    if (!cid || !target || !canSteer || submitting.current || !draft.trim()) return;
    if (saved && (saved.cid !== cid || saved.run_id !== target.id || saved.text !== draft.trim())) {
      setError('steerUnknown'); return;
    }
    const body: SteeringPending = saved || { cid, run_id: target.id, text: draft.trim(), submission_key: crypto.randomUUID(), session_id: target.session_id!, turn_id: target.turn_id! };
    localStorage.setItem('mini-codex-steering-' + cid, JSON.stringify(body));
    submitting.current = true; setPosting(true); setError('');
    try {
      await request('/conversations/' + cid + '/steering', body);
      localStorage.removeItem('mini-codex-steering-' + cid); localStorage.removeItem('mini-codex-draft-' + cid); setDraft('');
    } catch (e) {
      if (e instanceof RejectedRequest) localStorage.removeItem('mini-codex-steering-' + cid);
      if (e instanceof RejectedRequest || readSteering()) setError(e instanceof RejectedRequest ? e.message : 'steerUnknown');
    } finally { submitting.current = false; setPosting(false); }
  }
  useEffect(()=>{const pending=readPending();setLocalTools(pending?.conversation===cid?pending?.local_tools||false:false);setSnapshotChoice(pending?.conversation===cid?pending?.snapshot_id||null:null);setCodingTask(pending?.conversation===cid?pending?.coding_task||false:false);},[cid,projectId,workspace?.projects.find(p=>p.id===projectId)?.folder_revision]);
  useEffect(()=>{const saved=readPending();const value=saved?.conversation===cid?saved.review:localStorage.getItem('mini-codex-review-'+cid);setReview(value==='none'?'none':'auto_review');},[cid]);
  function rememberMcp(c:Conversation){
    const latest=newerMcpSelection(mcpSnapshots.current[c.id],{revision:c.revision,ids:c.mcp_selection||[]});
    mcpSnapshots.current[c.id]=latest;return latest;
  }
  async function chooseMcp(ids:string[]){
    if(!cid){setMcpIds(ids);return;}
    const previous=mcpIds;mcpSelecting.current=true;setMcpIds(ids);setPosting(true);setError('');
    try{const c:Conversation=await request('/conversations/'+cid+'/mcp',{ids});setConversation(old=>old?.id===c.id&&old.revision>c.revision?old:c);setMcpIds(rememberMcp(c).ids);}
    catch(e){setMcpIds(mcpSnapshots.current[cid]?.ids||previous);setError(e instanceof Error?e.message:'runFailed');}finally{mcpSelecting.current=false;setPosting(false);}
  }
  async function chooseSkill(value:Skill|null){
    if(value&&!mcpIds.includes('openai_docs')){setError('skillDependency');return;}
    if(!cid){setSkill(value);return;}
    const previousSkill=skill;skillSelecting.current=true;setSkill(value);setPosting(true);setError('');
    try{const current:Conversation=await request('/conversations/'+cid);const c:Conversation=await request('/conversations/'+cid+'/skills',{skill_id:value?.id||null,bundle_hash:value?.bundle_hash||null,revision:current.revision});const latest=newerSkillSelection(skillSnapshots.current[c.id],{revision:c.revision,skill:c.skill_selection||null});skillSnapshots.current[c.id]=latest;setSkill(latest.skill);setConversation(old=>old?.id===c.id&&old.revision>c.revision?old:c);}
    catch(e){setSkill(skillSnapshots.current[cid]?skillSnapshots.current[cid].skill:previousSkill);setError(e instanceof Error?e.message:'runFailed');}finally{skillSelecting.current=false;setPosting(false);}
  }
  function chooseReview(value:Review){setReview(value);if(cid)localStorage.setItem('mini-codex-review-'+cid,value);}
  async function send(event: FormEvent) {
    event.preventDefault();
    if (running) { await sendSteering(); return; }
    if (readSteering()) { setError('steerUnknown'); return; }
    const prompt = draft.trim();
    if(skill&&(!mcpIds.includes('openai_docs')||snapshotChoice||attachments.length||localTools||codingTask)){setError('skillDependency');return;}
    if(mcpIds.length&&(snapshotChoice||attachments.length||localTools||codingTask)){setError('mcpConflict');return;}
    if (snapshotChoice && attachments.length) { setError('snapshotAttachmentsConflict'); return; }
    if (!prompt || uploading || running || checking || submitting.current || !health || health.error || loadingWorkspace) return;
    submitting.current = true; setPosting(true); setError('');
    try {
      let id = cid;
      if (!id) {
        const c: Conversation = await request('/conversations', { project_id: projectId });
        id = c.id; localStorage.setItem(CONVERSATION_KEY, id); setCid(id); setConversation(c);
        await request('/selection', { project_id: projectId, conversation_id: id });
        await refreshWorkspace();
      }
      const current:Conversation=await request('/conversations/'+id);
      const saved = readPending();
      const pending: Pending = saved?.conversation === id && saved.prompt === prompt ? saved :
        { delegate,skill:skill?{id:skill.id,bundle_hash:skill.bundle_hash,revision:current.revision}:null,mcp_ids:mcpIds, conversation: id, prompt, request_id: crypto.randomUUID(), options: selected || undefined,attachment_ids:attachments.map(f=>f.id),snapshot_id:snapshotChoice,review,local_tools:!!snapshotChoice&&localTools,coding_task:!!snapshotChoice&&codingTask };
      localStorage.setItem(PENDING_KEY, JSON.stringify(pending));
      localStorage.setItem('mini-codex-review-'+id,pending.review||'auto_review');setReview(pending.review||'auto_review');
      if (pending.options) setOptions(pending.options);
      await request('/conversations/' + id + '/runs', { delegate:pending.delegate||false,skill:pending.skill||null,mcp_ids:pending.mcp_ids||[],prompt, request_id: pending.request_id, attachment_ids:pending.attachment_ids||[], snapshot_id:pending.snapshot_id||null,coding_task:pending.coding_task||false,local_tools:pending.local_tools||false,...(pending.review?{review:pending.review}:{}), ...(pending.options ? { options: pending.options } : {}) });
      // SSE may already have a newer revision. Both paths replace by revision, never append deltas.
      const snapshot: Conversation = await request('/conversations/' + id);
      setConversation(previous => previous?.id === id && previous.revision > snapshot.revision ? previous : snapshot);
      localStorage.removeItem(PENDING_KEY); localStorage.removeItem('mini-codex-draft-' + id); localStorage.removeItem('mini-codex-attachments-new'); setAttachments([]); setDraft('');setDelegate(false);
    } catch (e) { if(e instanceof RejectedRequest)localStorage.removeItem(PENDING_KEY);setError(e instanceof Error ? e.message : 'runFailed'); }
    finally { submitting.current = false; setPosting(false); }
  }
  function applyNavigation(pid: string | null, id: string | null) {
    localStorage.removeItem(PENDING_KEY);
    if (cid) localStorage.removeItem('mini-codex-draft-' + cid);
    if (id) localStorage.setItem(CONVERSATION_KEY, id); else localStorage.removeItem(CONVERSATION_KEY);
    localStorage.removeItem('mini-codex-attachments-'+(cid||'new'));
    for(const file of attachments)void request('/attachments/'+file.id+'/remove',{}).catch(()=>{});
    setAttachments(readAttachments(id));setOpened(null);
    setGoalManaged(false);setSkill(null);setMcpIds([]);setProjectId(pid); setCid(id); setConversation(null); setDraft(readSteering(id)?.text || ''); setError('');
  }
  async function performNavigation(pid: string | null, id: string | null) {
    setPosting(true);
    try { await request('/selection', { project_id: pid, conversation_id: id }); applyNavigation(pid, id); }
    catch (e) { setError(e instanceof Error ? e.message : 'storageFailed'); }
    finally { setPosting(false); }
  }
  function guardNavigation(action: NonNullable<typeof pendingNavigation>) {
    if (posting || uploading || submitting.current) return;
    if (draft.trim() || attachments.length || readPending()) { setPendingNavigation(action); return; }
    if (action.kind === 'create') setProjectOpen(true); else void performNavigation(action.pid, action.id);
  }
  function navigate(pid: string | null, id: string | null) {
    if (pid === projectId && id === cid && id !== null) return;
    guardNavigation({ kind: 'navigate', pid, id });
  }
  function newChat() { guardNavigation({ kind: 'navigate', pid: projectId, id: null }); }
  async function createProject(name: string,folder?:string|null) {
    const p = await request('/projects', { name,folder });
    try {
      await refreshWorkspace();
      await request('/selection', { project_id: p.id, conversation_id: null });
      applyNavigation(p.id, null);
    } catch { throw new Error('projectCreatedUnselected'); }
  }
  function describe(value: Options) {
    return `${value.model} · ${value.model_reasoning_effort || t.modelDefault} · ${value.service_tier}`;
  }
  return <><div className="workspace">
    <Sidebar t={t} workspace={workspace} projectId={projectId} cid={cid} disabled={posting || uploading || loadingWorkspace || !!health?.error}
      language={language} onLanguage={setLanguage} onNew={newChat} onNavigate={navigate} onManageFolder={(id,disconnect)=>setFolderPanel({id,disconnect})} onCreate={() => guardNavigation({ kind: 'create' })} />
    <main className="chat">
      <header><MCPOptions delegate={delegate} onDelegateChange={setDelegate} delegateAvailable={!conversation?.runs.length&&mcpIds.length===1&&mcpIds[0]==='openai_docs'&&!skill&&!attachments.length&&!snapshotChoice&&!localTools&&!codingTask} t={t} skills={health?.skills||[]} skill={skill} onSkillChange={value=>void chooseSkill(value)} skillLocked={!!conversation?.runs.some(r=>r.skill&&(r.session_id||['creating','unconfirmed'].includes(r.skill_state||'')))} servers={health?.settings.mcp_servers||[]} selected={mcpIds} disabled={running||posting||checking||loadingWorkspace||!health||!!health.error||!!pendingInput} onChange={ids=>void chooseMcp(ids)}/><h2>{conversation?.title || workspace?.projects.find(p => p.id === projectId)?.name || t.chat}</h2>{artifacts.length>0&&<button className="artifact-count" onClick={()=>{const last=artifacts.at(-1)!;setOpened({rid:last.rid,aid:last.artifact.id});}}>{t.artifacts} ({artifacts.length})</button>}<span className="mode">{health ? health.mode === 'fixture' ? t.fixture : t.agents : t.connecting}</span>{projectId&&workspace?.projects.filter(p=>p.id===projectId).map(p=><div className="project-workspace-bar" key={p.id}><button className="folder-chip" onClick={()=>setFolderPanel({id:p.id})}>{p.folder?.path.split(/[\\/]/).at(-1)||t.localFolder} · {tr(p.folder_status)}</button><button disabled={p.folder_status!=='folderConnected'} onClick={()=>setReviewProject(p.id)}>{t.reviewFiles}</button><SnapshotChoice p={p} t={t} value={snapshotChoice} onChange={setSnapshotChoice} disabled={!!skill||running||posting||attachments.length>0}/>{snapshotChoice&&<label className="snapshot-choice"><input type="checkbox" checked={codingTask} disabled={running||posting} onChange={e=>{setCodingTask(e.target.checked);if(e.target.checked)setLocalTools(false);}}/>{t.codingExercise}</label>}{p.snapshot&&<small title={p.snapshot.id}>{t.snapshotSaved}: {p.snapshot.entries.length} {t.filesCount}{p.snapshot.connection.id!==p.folder?.id?' · '+t.previousFolderSnapshot:''}</small>}</div>)}</header>
      <section className="messages" aria-label={t.chat} tabIndex={0}>
        {!cid&&<button disabled={posting||loadingWorkspace} onClick={()=>void request('/conversations',{project_id:projectId}).then(c=>{setCid(c.id);setConversation(c);localStorage.setItem(CONVERSATION_KEY,c.id);}).catch(e=>setError(e.message))}>{t.goalNew}</button>}
        {cid&&<Goals key={'goal-'+cid} cid={cid} empty={!conversation?.runs.length} t={t} onManaged={setGoalManaged}/>}
        {health?.mode==='fixture'&&cid&&!goalManaged&&<FoundationCard key={cid} cid={cid} t={t}/>}
        {!conversation?.runs.length && <div className="welcome"><h2>{t.heading}</h2>
          <button disabled={posting || running} onClick={() => setDraft(t.chatPrompt)}>{t.exampleChat}</button></div>}
        {cid && <p className="status">{t.conversationId}: <code>{cid}</code> · {connected ? t.connected : t.reconnecting}</p>}
        {conversation?.runs.map(run => <article id={'run-'+run.id} key={run.id} data-run-id={run.id}>
          {run.attachments.length>0&&<p className="run-attachments">{t.attachments}: {run.attachments.map(f=>f.name).join(', ')}</p>}
          {run.prompt && <p className="user-message">{run.goal_id?conversation.messages.find(m=>m.intended_run_id===run.id)?.text||t.goalTitle:run.prompt}</p>}<MarkdownAnswer text={run.goal_id?(()=>{try{return JSON.parse(run.text).summary||run.text;}catch{return run.text;}})():run.text} linkErrorLabel={t.linkFailed} />
          <p className="status" role="status">{tr(run.status)} · {t.runId}: <code>{run.id}</code></p>
          {conversation.messages.filter(m => m.intent === 'steering' && m.intended_run_id === run.id).map(m => <div className="steering-message" key={m.id} data-message-id={m.id}>
            <p className="user-message">{m.text}</p>
            <p className="status">{t.steering}: {tr('delivery_' + m.delivery_state)} · {tr('incorporation_' + m.incorporation_state)}</p>
            <p className="status">{t.steerActual}: <code>{m.actual_run_id || t.unconfirmedOptions}</code> · <code>{m.actual_turn_id || t.unconfirmedOptions}</code></p>
            {m.delivery_state === 'accepted' && !m.actual_turn_id && <p className="status">{t.steerPending}</p>}
            {m.error && <p role="alert">{tr(m.error)}</p>}
          </div>)}
          <DelegationCard value={run.delegation} t={t} onContinue={()=>void request('/runs/'+run.id+'/delegation/continue',{revision:conversation.revision}).catch(e=>setError(e.message))}/>
          <MCPRun binding={run.mcp} t={t}/>
          <SkillRun run={run} t={t} onCheck={()=>void request('/runs/'+run.id+'/approval/recheck',{}).catch(e=>setError(e.message))} onResume={()=>void request('/runs/'+run.id+'/skills/resume',{}).catch(e=>setError(e.message))}/>
          {run.local_actions&&run.local_actions.length>0&&<LocalActions rid={run.id} actions={run.local_actions} t={t} onRefresh={()=>{void request('/conversations/'+cid).then((c:Conversation)=>setConversation(old=>old?.id!==c.id||old.revision>c.revision?old:c)).catch(()=>setError('localLookupFailed'));}}/>}
          <BudgetSummary budget={run.budget} t={t} remote={run.last_confirmed_status}/>
          <details className="run-options"><summary>{t.runOptions}</summary>
            <ApprovalDetails run={run} t={t}/>
            <p>{t.requestedOptions}: {describe(run.settings)}</p>
            <p>{t.confirmedOptions}: {run.confirmed_settings ? describe(run.confirmed_settings) : t.unconfirmedOptions}</p>
            {run.settings_status === 'fixture' && <p>{t.fixtureOptions}</p>}
            {run.settings_status === 'mismatch' && <p role="alert">{t.optionsMismatch}</p>}
            <p>{t.compactionRequested}: {typeof run.settings.compaction_async === 'boolean' ? (run.settings.compaction_async ? t.compactionBackground : t.compactionBlocking) : t.unconfirmedOptions}</p>
            <p>{t.compactionConfirmed}: {run.settings_status === 'fixture' ? t.fixtureOptions : typeof run.confirmed_settings?.compaction_async === 'boolean' ? (run.confirmed_settings.compaction_async ? t.compactionBackground : t.compactionBlocking) : t.unconfirmedOptions}</p>
            <p>{t.compactionOccurrence}</p>
            <p>{t.compactionNote}</p>
            <p>{t.sessionId}: <code>{run.session_id || t.unconfirmedOptions}</code></p>
            <p>{t.tierPolicyNote}</p>
          </details>
          {run.coding_task&&<section className="snapshot-run" aria-label={t.codingResult}><strong>{t.codingResult}</strong><p>{tr('coding_'+run.coding_state)}</p><ApprovalSummary run={run} t={t} onCheck={()=>request('/runs/'+run.id+'/approval/recheck',{}).catch(e=>setError(e.message))}/>{run.coding_report&&<><p>{t.codingBefore}: {t.codingExit} {run.coding_report.before.exit_code} · {run.coding_report.before.tests_run} {t.codingTests} → {t.codingAfter}: {t.codingExit} {run.coding_report.after.exit_code} · {run.coding_report.after.tests_run} {t.codingTests}</p><ul>{run.coding_report.changes.map(c=><li key={c.path}><code>{c.path}</code></li>)}</ul></>}</section>}
          {run.status==='completed'&&['passed','fixture'].includes(run.coding_state)&&<LocalPatch rid={run.id} cid={conversation.id} t={t}/>}
          <SnapshotRun run={run} t={t} onResume={()=>request('/runs/'+run.id+'/snapshot/'+(run.status==='completed'?'verify':'resume'),{}).catch(e=>setError(e.message))}/>
          <WorkProgress run={run} t={t} messages={conversation.messages} onRefresh={()=>request('/runs/'+run.id+'/progress/refresh',{}).catch(e=>setError(e.message))}/>
          {run.artifacts.map(a=><button type="button" className="artifact-card" key={a.id} data-artifact-id={a.id} onClick={()=>setOpened({rid:run.id,aid:a.id})}><strong>▤ {a.name}</strong><small>{t.previewDocument} · {a.size} B</small></button>)}
          {['pending','fetching'].includes(run.artifact_state)&&run.status==='completed'&&<p className="status">{t.artifactFetching}</p>}
          {run.artifact_error&&<p role="alert">{tr(run.artifact_error)}</p>}
          {run.status==='completed'&&run.environment_type==='openai_hosted'&&['missing','unavailable'].includes(run.artifact_state)&&<button onClick={()=>request('/runs/'+run.id+(run.coding_task?'/snapshot/verify':'/artifacts/refresh'),{}).catch(e=>setError(e.message))}>{t.retryArtifacts}</button>}
          {run.recovery_state !== 'current' && <p className="status">{t.recovery}: {run.last_confirmed_status ? tr(run.last_confirmed_status) : t.unconfirmedOptions} · {run.last_checked_at || t.unconfirmedOptions}</p>}
          {(['unknown', 'waiting_action'].includes(run.status) || conversation.messages.some(m => m.intended_run_id === run.id && unresolved(m))) && <button onClick={() => request('/runs/' + run.id + '/recheck', {}).catch(() => setError('connectionFailed'))}>{t.recheck}</button>}
          {run.error && <p role="alert">{tr(run.error)}</p>}
          {(active(run) || conversation.messages.some(m => m.intended_run_id === run.id && unresolved(m))) && <button disabled={run.status === 'cancelling'} onClick={() => {
            request('/runs/' + run.id + '/cancel', {}).catch(() => setError('cancelUnconfirmed'));
          }}>{t.stop}</button>}
        </article>)}
        {(checking || loadingWorkspace) && <p role="status">{t.connecting}</p>}
        {health?.error && <p role="alert">{t.configInvalid}: {health.error}</p>}
        {error && <p role="alert">{tr(error)}</p>}
        {(!health || error || (cid && !connected)) && <button onClick={() => setRetry(x => x + 1)}>{t.retry}</button>}
      </section>
      <form className="chat-form" onSubmit={send}>
        <p className="options-note">{running ? t.nextRunOptions : retryingPending ? t.pendingOptions : t.optionsNote}</p>
        <p className="options-note">{goalManaged?t.goalManaged:!running&&conversation?.runs.some(r=>r.delegation)?t.delegationNewConversation:running ? canSteer ? t.steerHint : t.steerUnavailable : ''}</p>
        {followupReady && <button type="button" onClick={() => setFollowupConfirm(true)}>{t.steerFollowup}</button>}
        <div className="composer">
        <AttachmentComposer t={t} files={attachments} disabled={!!skill||posting||uploading||running||!health||!!health.error||!!readPending()} onFiles={setAttachments} onBusy={setUploading} onError={setError} onExample={kind=>setDraft(kind==='csv'?t.csvPrompt:t.documentPrompt)}/>
        <textarea disabled={posting || checking || loadingWorkspace || !!health?.error} aria-label={t.placeholder}
          placeholder={t.placeholder} value={draft} maxLength={4000} onChange={e => { setDraft(e.target.value); if (cid) localStorage.setItem('mini-codex-draft-' + cid, e.target.value); }}/>
        <div className="composer-actions"><ApprovalIndicator t={t} value={pendingInput?.conversation===cid?(pendingInput.review||'auto_review'):running?(target.approval_requested==='none'?'none':'auto_review'):review} onChange={chooseReview}
          disabled={posting||running||uploading||checking||loadingWorkspace||!health||!!health.error||pendingInput?.conversation===cid}
          coding={!!skill||!!target?.skill||!!(pendingInput?.conversation===cid?pendingInput.coding_task:running?target.coding_task:snapshotChoice&&codingTask)} pinned={pendingInput?.conversation===cid}
          local={!!(pendingInput?.conversation===cid?pendingInput.local_tools:running?target.local_tools:snapshotChoice&&localTools)} localReady={!!snapshotChoice&&attachments.length===0}
          waiting={!!target?.local_actions?.some(a=>a.state==='pending')} onLocalChange={value=>{setLocalTools(value);if(value)setCodingTask(false);}}/><div className="model-actions"><ExecutionOptions t={t} value={selected} capabilities={health?.capabilities || {}} disabled={posting || !health || !!health.error} onChange={setOptions} />
        {target && <button type="button" aria-label={t.stopActive} disabled={target.status === 'cancelling'} onClick={() => request('/runs/' + target.id + '/cancel', {}).catch(() => setError('cancelUnconfirmed'))}>■</button>}
        <button className="primary send-button" aria-label={running ? t.steerSend : t.send} title={running ? t.steerSend : t.send} disabled={goalManaged || posting || uploading || (running && !canSteer) || checking || loadingWorkspace || !health || !!health.error || !draft.trim()}>↑</button></div></div>
      </div></form>
    </main>
    {opened&&<ArtifactPanel key={opened.rid+'/'+opened.aid} t={t} rid={opened.rid} aid={opened.aid} onClose={()=>setOpened(null)}/>}
  </div>
    {followupConfirm && <Dialog title={t.steerFollowup} closeLabel={t.close} onClose={() => setFollowupConfirm(false)}>
      <p>{t.steerFollowupWarning}</p><div className="dialog-actions"><button type="button" autoFocus data-autofocus onClick={() => setFollowupConfirm(false)}>{t.cancel}</button>
        <button type="button" className="primary" disabled={!followupReady} onClick={useFollowupDraft}>{t.steerFollowupConfirm}</button></div>
    </Dialog>}
    {folderPanel&&workspace?.projects.filter(p=>p.id===folderPanel.id).map(p=><FolderDialog key={p.id} p={p} t={t} fixture={!!health?.workspace_fixture_picker} disconnect={folderPanel.disconnect} onClose={()=>setFolderPanel(null)} onUpdated={refreshWorkspace}/>)}
    {reviewProject&&workspace?.projects.filter(p=>p.id===reviewProject).map(p=><FileReviewDialog key={p.id} p={p} t={t} onClose={()=>setReviewProject(null)} onUpdated={refreshWorkspace}/>)}
    {projectOpen && <ProjectDialog fixture={!!health?.workspace_fixture_picker} t={t} onClose={() => setProjectOpen(false)} onCreate={createProject} onRefresh={refreshWorkspace} />}
    {pendingNavigation && <Dialog title={t.discardTitle} closeLabel={t.close} onClose={() => setPendingNavigation(null)}>
      <p>{t.discardMessage}</p><div className="dialog-actions"><button type="button" autoFocus data-autofocus onClick={() => setPendingNavigation(null)}>{t.cancel}</button>
        <button type="button" className="primary" onClick={() => { const action = pendingNavigation; setPendingNavigation(null); if (action.kind === 'create') setProjectOpen(true); else void performNavigation(action.pid, action.id); }}>{t.discard}</button></div>
    </Dialog>}
  </>;
}
createRoot(document.getElementById('root')!).render(<App />);
