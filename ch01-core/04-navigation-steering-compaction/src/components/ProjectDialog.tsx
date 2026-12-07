import { useState } from 'react';
import type en from '../i18n/locales/en.json';
import { Dialog } from './ux';
export class RejectedRequest extends Error {}
export function ProjectDialog({ t, onClose, onCreate, onRefresh }: {
  t: typeof en; onClose: () => void; onCreate: (name: string) => Promise<void>; onRefresh: () => Promise<unknown>;
}) {
  const [name, setName] = useState(''); const [busy, setBusy] = useState(false);
  const [error, setError] = useState(''); const [uncertain, setUncertain] = useState(false);
  const valid = name.trim().length > 0 && name.trim().length <= 80;
  return <Dialog title={t.createProject} closeLabel={t.close} busy={busy} onClose={onClose}>
    <form className="project-form" onSubmit={async e => {
      e.preventDefault(); if (!valid || busy || uncertain) return;
      setBusy(true); setError('');
      try { await onCreate(name.trim()); onClose(); }
      catch (e) {
        const unknown = !(e instanceof RejectedRequest); setUncertain(unknown);
        setError(e instanceof Error && e.message === 'projectCreatedUnselected' ? t.projectCreatedUnselected : unknown ? t.projectUncertain : t.projectCreateFailed);
      } finally { setBusy(false); }
    }}>
      <label>{t.projectName}<span className="project-input"><span aria-hidden="true">▱</span><input autoFocus data-autofocus aria-label={t.projectName} maxLength={80} value={name} disabled={busy} onChange={e => setName(e.target.value)} /></span></label>
      <p className="field-note">{t.projectNameHint}</p>
      {error && <p role="alert">{error}</p>}
      {uncertain && <button type="button" disabled={busy} onClick={async () => {
        setBusy(true); try { await onRefresh(); setError(t.projectListRefreshed); } catch { setError(t.storageFailed); } finally { setBusy(false); }
      }}>{t.refreshProjects}</button>}
      <div className="dialog-actions"><button type="button" disabled={busy} onClick={onClose}>{t.cancel}</button><button className="primary" disabled={busy || !valid || uncertain}>{busy ? t.creatingProject : t.createProject}</button></div>
    </form>
  </Dialog>;
}
