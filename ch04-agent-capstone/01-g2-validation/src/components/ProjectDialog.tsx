import { useState } from 'react';
import type en from '../i18n/locales/en.json';
import { Dialog } from './ux';
import {FolderChoice} from './ProjectWorkspace';
export class RejectedRequest extends Error {}
export function ProjectDialog({ t, onClose, onCreate, onRefresh, fixture=false }: {
  t: typeof en; onClose: () => void; onCreate: (name: string,folder?:string|null) => Promise<void>; onRefresh: () => Promise<unknown>; fixture?:boolean;
}) {
  const [folder,setFolder]=useState<string|null>(null),[picking,setPicking]=useState(false);
  const [name, setName] = useState(''); const [busy, setBusy] = useState(false);
  const [error, setError] = useState(''); const [uncertain, setUncertain] = useState(false);
  const valid = name.trim().length > 0 && name.trim().length <= 80;
  return <Dialog title={t.createProject} closeLabel={t.close} busy={busy||picking} onClose={onClose}>
    <form className="project-form" onSubmit={async e => {
      e.preventDefault(); if (!valid || busy || picking || uncertain) return;
      setBusy(true); setError('');
      try { await onCreate(name.trim(),folder); onClose(); }
      catch (e) {
        const unknown = !(e instanceof RejectedRequest); setUncertain(unknown);
        setError(e instanceof Error && e.message === 'projectCreatedUnselected' ? t.projectCreatedUnselected : unknown ? t.projectUncertain : e instanceof Error&&e.message==='folderUnavailable'?t.folderUnavailable:t.projectCreateFailed);
      } finally { setBusy(false); }
    }}>
      <label>{t.projectName}<span className="project-input"><span aria-hidden="true">▱</span><input autoFocus data-autofocus aria-label={t.projectName} maxLength={80} value={name} disabled={busy||picking} onChange={e => setName(e.target.value)} /></span></label>
      <p className="field-note">{t.projectNameHint}</p>
      <FolderChoice t={t} path={folder} onChange={setFolder} fixture={fixture} disabled={busy||uncertain} onBusy={setPicking}/>
      {error && <p role="alert">{error}</p>}
      {uncertain && <button type="button" disabled={busy||picking} onClick={async () => {
        setBusy(true); try { await onRefresh(); setError(t.projectListRefreshed); } catch { setError(t.storageFailed); } finally { setBusy(false); }
      }}>{t.refreshProjects}</button>}
      <div className="dialog-actions"><button type="button" disabled={busy||picking} onClick={onClose}>{t.cancel}</button><button className="primary" disabled={busy || picking || !valid || uncertain}>{busy ? t.creatingProject : t.createProject}</button></div>
    </form>
  </Dialog>;
}
