import { useState, type MouseEvent } from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { isTauri } from '@tauri-apps/api/core';
import { openUrl } from '@tauri-apps/plugin-opener';

export function safeLink(url: string): string {
  // Only absolute web links: no relative/file/data/javascript URLs or credentials.
  try {
    const parsed = new URL(url);
    return /^https?:$/.test(parsed.protocol) && !parsed.username && !parsed.password ? parsed.href : '';
  } catch { return ''; }
}

export function MarkdownAnswer({ text, linkErrorLabel }: { text: string; linkErrorLabel: string }) {
  const [linkError, setLinkError] = useState(false);
  async function openLink(event: MouseEvent<HTMLAnchorElement>, href: string) {
    if (!isTauri()) return; // Browser opens a separate tab through the anchor's native action.
    event.preventDefault();
    try { await openUrl(href); setLinkError(false); }
    catch { setLinkError(true); }
  }
  return <div className="answer">
    <Markdown remarkPlugins={[remarkGfm]} skipHtml urlTransform={safeLink} components={{
      img: () => null,
      a: ({ href, children }) => {
        const safe = href ? safeLink(href) : '';
        return safe ? <a href={safe} target="_blank" rel="noopener noreferrer" onClick={event => void openLink(event, safe)}>{children}</a>
          : <span>{children}</span>;
      },
      table: ({ children }) => <div className="table-scroll" tabIndex={0}><table>{children}</table></div>,
    }}>{text}</Markdown>
    {linkError && <p role="alert">{linkErrorLabel}</p>}
  </div>;
}
