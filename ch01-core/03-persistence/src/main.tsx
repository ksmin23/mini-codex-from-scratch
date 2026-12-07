import { useEffect, useRef, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import en from './i18n/locales/en.json';
import ko from './i18n/locales/ko.json';
import './style.css';
import { ExecutionOptions, type Capabilities, type Options } from './components/ExecutionOptions';
import { MarkdownAnswer } from './components/MarkdownAnswer';

type Status = 'queued' | 'running' | 'cancelling' | 'completed' | 'failed' | 'cancelled' | 'unknown' | 'waiting_action';
type Run = { id: string; request_id: string; prompt: string; text: string; status: Status;
  error: string | null; session_id: string | null; turn_id: string | null;
  settings: Options; confirmed_settings: Options | null; settings_status: string; last_confirmed_status: string | null; last_checked_at: string | null; recovery_state: string };
type Summary = { id: string; project_id: string | null; title: string; updated_at: string };
type Conversation = Summary & { revision: number; runs: Run[]; storage_error: boolean };
type Workspace = { projects: { id: string; name: string }[]; conversations: Summary[]; selection: { project_id: string | null; conversation_id: string | null } };
type Health = { mode: 'fixture' | 'agents'; settings: Options & { request_timeout_seconds: number }; error: string | null;
  capabilities: Capabilities };
type Pending = { conversation: string; prompt: string; request_id: string; options?: Options };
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
  if (!response.ok) throw new Error(data.error || 'runFailed');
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
  const [draft, setDraft] = useState(() => readPending()?.prompt || '');
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [projectName, setProjectName] = useState('');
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
  const running = conversation?.runs.some(active) || false;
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
      if (snapshot.storage_error) setError('storageFailed');
      setWorkspace(current => current ? { ...current, conversations: current.conversations.map(c => c.id === snapshot.id ? { ...c, title: snapshot.title, updated_at: snapshot.updated_at } : c).sort((a, b) => b.updated_at.localeCompare(a.updated_at)) } : current);
      const pending = readPending();
      if (pending?.conversation === cid && snapshot.runs.some(r => r.request_id === pending.request_id)) {
        localStorage.removeItem(PENDING_KEY);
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

  async function send(event: FormEvent) {
    event.preventDefault();
    const prompt = draft.trim();
    if (!prompt || running || checking || submitting.current || !health || health.error || loadingWorkspace) return;
    submitting.current = true; setPosting(true); setError('');
    try {
      let id = cid;
      if (!id) {
        const c: Conversation = await request('/conversations', { project_id: projectId });
        id = c.id; localStorage.setItem(CONVERSATION_KEY, id); setCid(id); setConversation(c);
        await request('/selection', { project_id: projectId, conversation_id: id });
        await refreshWorkspace();
      }
      const saved = readPending();
      const pending: Pending = saved?.conversation === id && saved.prompt === prompt ? saved :
        { conversation: id, prompt, request_id: crypto.randomUUID(), options: selected || undefined };
      localStorage.setItem(PENDING_KEY, JSON.stringify(pending));
      if (pending.options) setOptions(pending.options);
      await request('/conversations/' + id + '/runs', { prompt, request_id: pending.request_id, ...(pending.options ? { options: pending.options } : {}) });
      // SSE may already have a newer revision. Both paths replace by revision, never append deltas.
      const snapshot: Conversation = await request('/conversations/' + id);
      setConversation(previous => previous?.id === id && previous.revision > snapshot.revision ? previous : snapshot);
      localStorage.removeItem(PENDING_KEY); setDraft('');
    } catch (e) { setError(e instanceof Error ? e.message : 'runFailed'); }
    finally { submitting.current = false; setPosting(false); }
  }
  async function navigate(pid: string | null, id: string | null) {
    if (posting || submitting.current) return;
    setPosting(true);
    try {
      await request('/selection', { project_id: pid, conversation_id: id });
      localStorage.removeItem(PENDING_KEY);
      if (id) localStorage.setItem(CONVERSATION_KEY, id); else localStorage.removeItem(CONVERSATION_KEY);
      setProjectId(pid); setCid(id); setConversation(null); setDraft(''); setError('');
    } catch (e) { setError(e instanceof Error ? e.message : 'storageFailed'); }
    finally { setPosting(false); }
  }
  async function newChat() { await navigate(projectId, null); }
  async function createProject() {
    if (!projectName.trim() || posting) return;
    setPosting(true);
    try {
      const p = await request('/projects', { name: projectName.trim() });
      await request('/selection', { project_id: p.id, conversation_id: null });
      localStorage.removeItem(CONVERSATION_KEY); localStorage.removeItem(PENDING_KEY);
      setProjectId(p.id); setCid(null); setConversation(null); setDraft(''); setProjectName('');
      await refreshWorkspace(); setError('');
    } catch (e) { setError(e instanceof Error ? e.message : 'storageFailed'); }
    finally { setPosting(false); }
  }
  function describe(value: Options) {
    return `${value.model} · ${value.model_reasoning_effort || t.modelDefault} · ${value.service_tier}`;
  }
  return <div className="workspace">
    <aside className="sidebar">
      <h1>Mini-Codex</h1>
      <button className="new-chat" disabled={posting || loadingWorkspace || !!health?.error} onClick={newChat}>{t.newChat}</button>
      <div className="library">
        <label>{t.project}<select aria-label={t.project} value={projectId || ''} disabled={posting || loadingWorkspace || !!health?.error}
          onChange={e => void navigate(e.target.value || null, null)}>
          <option value="">{t.unassigned}</option>
          {workspace?.projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select></label>
        <label>{t.projectName}<input aria-label={t.projectName} maxLength={80} value={projectName} disabled={posting || !!health?.error}
          onChange={e => setProjectName(e.target.value)} /></label>
        <button disabled={posting || loadingWorkspace || !!health?.error || !projectName.trim()} onClick={createProject}>{t.createProject}</button>
        <h2>{t.conversations}</h2>
        <nav aria-label={t.conversations}>
          {workspace?.conversations.filter(c => c.project_id === projectId).map(c => <button key={c.id}
            aria-current={c.id === cid ? 'page' : undefined} disabled={posting} onClick={() => void navigate(c.project_id, c.id)}>
            {c.title || t.chat}</button>)}
          {workspace && !workspace.conversations.some(c => c.project_id === projectId) && <p>{t.noConversations}</p>}
        </nav>
      </div>
      <label className="language">{t.language}<select value={language} onChange={e => setLanguage(e.target.value as 'ko' | 'en')}>
        <option value="ko">한국어</option><option value="en">English</option>
      </select></label>
    </aside>
    <main className="chat">
      <header><h2>{conversation?.title || workspace?.projects.find(p => p.id === projectId)?.name || t.chat}</h2><span className="mode">{health ? health.mode === 'fixture' ? t.fixture : t.agents : t.connecting}</span></header>
      <section className="messages" aria-label={t.chat} tabIndex={0}>
        {!conversation?.runs.length && <div className="welcome"><h2>{t.heading}</h2>
          <button disabled={posting || running} onClick={() => setDraft(t.chatPrompt)}>{t.exampleChat}</button></div>}
        {cid && <p className="status">{t.conversationId}: <code>{cid}</code> · {connected ? t.connected : t.reconnecting}</p>}
        {conversation?.runs.map(run => <article key={run.id} data-run-id={run.id}>
          <p className="user-message">{run.prompt}</p><MarkdownAnswer text={run.text} linkErrorLabel={t.linkFailed} />
          <p className="status" role="status">{tr(run.status)} · {t.runId}: <code>{run.id}</code></p>
          <details className="run-options"><summary>{t.runOptions}</summary>
            <p>{t.requestedOptions}: {describe(run.settings)}</p>
            <p>{t.confirmedOptions}: {run.confirmed_settings ? describe(run.confirmed_settings) : t.unconfirmedOptions}</p>
            {run.settings_status === 'fixture' && <p>{t.fixtureOptions}</p>}
            {run.settings_status === 'mismatch' && <p role="alert">{t.optionsMismatch}</p>}
            <p>{t.tierPolicyNote}</p>
          </details>
          {run.recovery_state !== 'current' && <p className="status">{t.recovery}: {run.last_confirmed_status ? tr(run.last_confirmed_status) : t.unconfirmedOptions} · {run.last_checked_at || t.unconfirmedOptions}</p>}
          {['unknown', 'waiting_action'].includes(run.status) && <button onClick={() => request('/runs/' + run.id + '/recheck', {}).catch(() => setError('connectionFailed'))}>{t.recheck}</button>}
          {run.error && <p role="alert">{tr(run.error)}</p>}
          {active(run) && <button disabled={run.status === 'cancelling'} onClick={() => {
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
        <div className="composer">
          <textarea disabled={posting || running || checking || loadingWorkspace || !!health?.error} aria-label={t.placeholder}
            placeholder={t.placeholder} value={draft} maxLength={4000} onChange={e => setDraft(e.target.value)}/>
          <div className="composer-actions">
            <ExecutionOptions t={t} value={selected} capabilities={health?.capabilities || {}} disabled={posting || !health || !!health.error} onChange={setOptions} />
            <button className="primary send-button" aria-label={t.send} title={t.send} disabled={posting || running || checking || loadingWorkspace || !health || !!health.error || !draft.trim()}>↑</button>
          </div>
        </div>
      </form>
    </main>
  </div>;
}
createRoot(document.getElementById('root')!).render(<App />);
