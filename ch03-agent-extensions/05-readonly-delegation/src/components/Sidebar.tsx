import { useEffect, useRef, useState } from 'react';
import type en from '../i18n/locales/en.json';
import {ProjectFolderMenu,type Project} from './ProjectWorkspace';
import { menuKeys, useDismiss } from './ux';
export type Summary = { id: string; project_id: string | null; title: string; updated_at: string };
export type Workspace = { projects: Project[]; conversations: Summary[]; selection: { project_id: string | null; conversation_id: string | null } };
export function Sidebar({ t, workspace, projectId, cid, disabled, language, onLanguage, onNew, onNavigate, onCreate, onManageFolder }: {
  t: typeof en; workspace: Workspace | null; projectId: string | null; cid: string | null; disabled: boolean;
  language: string; onLanguage: (value: 'ko' | 'en') => void; onNew: () => void;
  onNavigate: (pid: string | null, id: string | null) => void; onCreate: () => void; onManageFolder:(id:string,disconnect?:boolean)=>void;
}) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [menu, setMenu] = useState(false);
  const anchor = useRef<HTMLDivElement>(null); const trigger = useRef<HTMLButtonElement>(null);
  const close = () => { setMenu(false); trigger.current?.focus(); };
  useDismiss(menu, anchor, close);
  useEffect(() => { if (projectId) setExpanded(old => new Set([...old, projectId])); }, [projectId]);
  const conversations = workspace?.conversations || [];
  const row = (c: Summary, recent = false) => <button type="button" key={c.id} aria-current={c.id === cid ? 'page' : undefined}
    aria-label={c.title || t.untitledConversation} data-conversation-id={c.id} disabled={disabled} onClick={() => onNavigate(c.project_id, c.id)} className="conversation-link">
    <span>◻ <span>{c.title || t.untitledConversation}</span></span>{recent && c.project_id && <small>{workspace?.projects.find(p => p.id === c.project_id)?.name}</small>}
  </button>;
  return <aside className="sidebar">
    <h1>Mini-Codex</h1>
    <button type="button" className="new-chat" aria-label={t.newChat} disabled={disabled} onClick={onNew}>＋ {t.newChat}</button>
    <div className="library">
      <div className="section-heading"><h2>{t.projects}</h2><div ref={anchor} className="project-menu-anchor">
        <button type="button" ref={trigger} className="icon-button" aria-label={t.addProject} aria-expanded={menu} aria-haspopup="menu" disabled={disabled}
          onClick={() => setMenu(x => !x)} onKeyDown={e => { if (e.key === 'ArrowDown') { e.preventDefault(); setMenu(true); } }}>＋</button>
        {menu && <div className="project-menu" role="menu" aria-label={t.projects} onKeyDown={menuKeys}>
          <button type="button" role="menuitem" autoFocus onClick={() => { close(); onCreate(); }}>▱ {t.newProject}</button>
        </div>}
      </div></div>
      <section aria-label={t.projects}>
        <button type="button" className="project-name" aria-current={projectId === null && cid === null ? 'page' : undefined} disabled={disabled} onClick={() => onNavigate(null, null)}>{t.unassigned}</button>
        {workspace?.projects.map(p => <div key={p.id} className="project-group">
          <div className="project-row"><button type="button" className="fold-button" aria-label={`${t.toggleProject}: ${p.name}`} aria-expanded={expanded.has(p.id)}
            onClick={() => setExpanded(old => { const next = new Set(old); if (next.has(p.id)) next.delete(p.id); else next.add(p.id); return next; })}>{expanded.has(p.id) ? '⌄' : '›'}</button>
            <button type="button" className="project-name" title={p.name} aria-pressed={projectId === p.id} aria-current={projectId === p.id && !cid ? 'page' : undefined} disabled={disabled} onClick={() => onNavigate(p.id, null)}>▱ {p.name}</button><ProjectFolderMenu p={p} t={t} onManage={onManageFolder} disabled={disabled}/>
          </div>
          {expanded.has(p.id) && <div className="project-chats" role="group" aria-label={p.name}>{conversations.filter(c => c.project_id === p.id).map(c => row(c))}
            {!conversations.some(c => c.project_id === p.id) && <p>{t.noConversations}</p>}</div>}
        </div>)}
      </section>
      <h2 className="recents-heading">{t.recents}</h2>
      <nav aria-label={t.conversations}>{conversations.map(c => row(c, true))}{!conversations.length && <p>{t.noConversations}</p>}</nav>
    </div>
    <label className="language">{t.language}<select value={language} onChange={e => onLanguage(e.target.value as 'ko' | 'en')}>
      <option value="ko">한국어</option><option value="en">English</option>
    </select></label>
  </aside>;
}
