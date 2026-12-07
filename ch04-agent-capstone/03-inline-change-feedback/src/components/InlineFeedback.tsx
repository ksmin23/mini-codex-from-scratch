import {useEffect, useRef, useState} from 'react';
import type en from '../i18n/locales/en.json';

type Labels = typeof en;
type Row = {side: 'old' | 'new'; line: number; kind: 'context' | 'remove' | 'add'; text: string; hash: string};
type Note = {id: string; revision: number; run_id: string; version: string; path: string; side: Row['side']; line: number; line_text: string; text: string};
type View = {run_id: string; snapshot_id: string; version: string; current_run_id: string; files: {path: string; rows: (Row | null)[]}[]; notes: Note[]};
type Submission = {id: string; revision: number; version: string; request_id: string; prompt: string};
type Receipt = {id: string};

export function InlineFeedback({rid, cid, t}: {rid: string; cid: string; t: Labels}) {
  const key = 'mini-codex-inline-feedback-' + cid;
  const readPending = () => {
    try { return JSON.parse(localStorage.getItem(key) || 'null') as (Submission & {run_id: string}) | null; }
    catch { return null; }
  };
  const [view, setView] = useState<View>();
  const [anchor, setAnchor] = useState<{path: string; row: Row}>();
  const [reanchor, setReanchor] = useState<Note>();
  const [selected, setSelected] = useState<Note>();
  const [text, setText] = useState('');
  const [prompt, setPrompt] = useState('');
  const [error, setError] = useState('');
  const [receipt, setReceipt] = useState('');
  const [pending, setPending] = useState(() => readPending());
  const lock = useRef(false);
  const [busy, setBusy] = useState(false);
  const rowButton = useRef<HTMLButtonElement | null>(null);

  async function request<T>(suffix = '', body?: object): Promise<T> {
    const result = await fetch('http://127.0.0.1:8765/api/runs/' + rid + '/feedback' + suffix,
      body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    const data = await result.json();
    if (!result.ok) throw Object.assign(new Error(data.error), {status: result.status});
    return data;
  }
  function report(e: unknown) {
    setError(e instanceof Error && e.message in t ? t[e.message as keyof Labels] : t.feedbackConnection);
  }
  async function refresh() {
    try { setView(await request<View>()); }
    catch (e) { report(e); }
  }
  function clearPending(saved: NonNullable<ReturnType<typeof readPending>>) {
    if (readPending()?.request_id === saved.request_id) localStorage.removeItem(key);
    setPending(readPending());
  }
  async function check(saved: NonNullable<ReturnType<typeof readPending>>) {
    try {
      const run = await request<Receipt>('/requests/' + saved.request_id);
      clearPending(saved);
      setReceipt(run.id);
      setSelected(undefined);
      setError('');
      await refresh();
    } catch (e) { report(e); }
  }
  useEffect(() => {
    let visible = true;
    request<View>().then(data => {if (visible) setView(data);}).catch(e => {if (visible) report(e);});
    const saved = readPending();
    if (saved?.run_id === rid) void mutate(() => check(saved));
    return () => {visible = false;};
  }, [rid, cid]);

  async function mutate(action: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError('');
    try { await action(); }
    catch (e) {
      report(e);
      if (e instanceof Error && e.message === 'feedbackStale') {
        setAnchor(undefined);
        setReanchor(undefined);
        setSelected(undefined);
        await refresh();
      }
    } finally { lock.current = false; setBusy(false); }
  }
  function submit(saved: NonNullable<ReturnType<typeof readPending>>) {
    void mutate(async () => {
      const existing = readPending();
      if (existing && existing.request_id !== saved.request_id) {
        setPending(existing);
        return;
      }
      localStorage.setItem(key, JSON.stringify(saved));
      setPending(saved);
      try {
        const run = await request<Receipt>('/submit', saved);
        clearPending(saved);
        setSelected(undefined);
        setReceipt(run.id);
      } catch (e) {
        const status = (e as {status?: number}).status;
        if (status !== undefined && status >= 400 && status < 500 && status !== 408) {
          clearPending(saved);
        }
        throw e;
      }
    });
  }

  const current = view?.current_run_id === rid;
  const stale = (note: Note) => !current || note.run_id !== rid || note.version !== view?.version;
  return <section className="inline-feedback" aria-label={t.feedbackTitle}>
    <h3>{t.feedbackTitle}</h3>
    {view && <p className="feedback-source">{t.feedbackSourceRun} <code>{view.run_id}</code> · {t.patchBaseline} <code>{view.snapshot_id}</code></p>}
    <button type="button" disabled={busy} onClick={() => void refresh()}>{t.feedbackRefresh}</button>
    {pending && pending.run_id !== rid && <p role="status">{t.feedbackPending} <code>{pending.run_id}</code></p>}
    {view && !current && <p role="status">{t.feedbackOpenLatest} <code>{view.current_run_id}</code></p>}
    {view?.files.map(file => <div className="feedback-file" key={file.path}>
      <h4><code>{file.path}</code></h4>
      <div className="feedback-lines">
        {file.rows.map((row, index) => row ? <div key={row.side + row.line} className={'feedback-line ' + row.kind}>
          <button type="button" disabled={!current || busy || !!reanchor && reanchor.path !== file.path}
            aria-label={t.feedbackAdd + ' ' + file.path + ' ' + t[row.side === 'old' ? 'feedbackOld' : 'feedbackNew'] + ' ' + row.line}
            onClick={e => {rowButton.current = e.currentTarget; setAnchor({path: file.path, row}); setText('');}}>
            {t[row.side === 'old' ? 'feedbackOld' : 'feedbackNew']} {row.line}
          </button><code>{row.text.replace(/\r?\n$/, '')}</code>
          {anchor?.path === file.path && anchor.row === row && <div className="feedback-editor">
            {reanchor ? <p>{reanchor.text}</p> : <label>{t.feedbackComment}<textarea autoFocus value={text} maxLength={4000} onChange={e => setText(e.target.value)}/></label>}
            <button type="button" disabled={busy || !reanchor && !text.trim()} onClick={() => void mutate(async () => {
              await request('', {version: view.version, path: file.path, side: row.side, line: row.line,
                line_hash: row.hash, ...(reanchor ? {id: reanchor.id, revision: reanchor.revision} : {text})});
              setAnchor(undefined);
              setReanchor(undefined);
              await refresh();
            })}>{reanchor ? t.feedbackConfirm : t.feedbackSave}</button>
            <button type="button" onClick={() => {setAnchor(undefined); setReanchor(undefined); rowButton.current?.focus();}}>{t.cancel}</button>
          </div>}
        </div> : <div key={'hunk-' + index} aria-hidden="true">⋯</div>)}
      </div>
    </div>)}
    {!!view?.notes.length && <ul>{view.notes.map(note => <li key={note.id}>
      <p><code>{note.path}</code> · {t[note.side === 'old' ? 'feedbackOld' : 'feedbackNew']} {note.line}</p>
      <pre>{note.line_text}</pre><p>{note.text}</p>
      {stale(note) ? <><p role="status">{t.feedbackStale}</p>{current && view.files.some(file => file.path === note.path) &&
        <button type="button" disabled={busy} onClick={() => {setReanchor(note); setAnchor(undefined);}}>{t.feedbackReanchor}</button>}</> :
        <button type="button" disabled={busy || !!pending} onClick={() => {setSelected(note); setPrompt('');}}>{t.feedbackFollowup}</button>}
    </li>)}</ul>}
    {reanchor && <p role="status">{t.feedbackPickLine} <code>{reanchor.path}</code></p>}
    {selected && !stale(selected) && !pending && <div className="feedback-editor">
      <p>{selected.text}</p>
      <label>{t.feedbackPrompt}<textarea value={prompt} maxLength={4000} onChange={e => setPrompt(e.target.value)}/></label>
      <button type="button" disabled={busy || !prompt.trim()} onClick={() => submit({run_id: rid, id: selected.id,
        revision: selected.revision, version: selected.version, request_id: crypto.randomUUID(), prompt: prompt.trim()})}>{t.feedbackSend}</button>
      <button type="button" onClick={() => setSelected(undefined)}>{t.cancel}</button>
    </div>}
    {pending?.run_id === rid && <p role="status">{t.feedbackPending}{' '}
      <button type="button" disabled={busy} onClick={() => void mutate(() => check(pending))}>{t.feedbackCheck}</button>
      <button type="button" disabled={busy} onClick={() => submit(pending)}>{t.feedbackRetry}</button></p>}
    {receipt && <p role="status">{t.feedbackAccepted} <code>{receipt}</code></p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
