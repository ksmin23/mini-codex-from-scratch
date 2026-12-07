import { useEffect, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import en from './i18n/locales/en.json';
import ko from './i18n/locales/ko.json';
import './style.css';
import { MarkdownAnswer } from './components/MarkdownAnswer';

type Message = { prompt: string; text: string };
const API = 'http://127.0.0.1:8765/api';

function App() {
  const [language, setLanguage] = useState<'en' | 'ko'>(() => {
    const saved = localStorage.getItem('mini-codex-language');
    return saved === 'ko' || saved === 'en' ? saved
      : navigator.language.startsWith('ko') ? 'ko' : 'en';
  });
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState('');
  const [failed, setFailed] = useState(false);
  const [sending, setSending] = useState(false);
  const t = language === 'ko' ? ko : en;

  useEffect(() => {
    document.documentElement.lang = language;
    localStorage.setItem('mini-codex-language', language);
  }, [language]);

  async function send(event: FormEvent) {
    event.preventDefault();
    const prompt = draft.trim();
    if (!prompt || sending) return;
    setSending(true);
    setFailed(false);
    try {
      const response = await fetch(API + '/chat', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      });
      if (!response.ok) throw new Error(String(response.status));
      const { text } = await response.json();
      setMessages(current => [...current, { prompt, text }]);
      setDraft('');
    } catch {
      setFailed(true);
    } finally {
      setSending(false);
    }
  }

  return <div className="workspace">
    <aside className="sidebar">
      <h1>Mini-Codex</h1>
      <button className="new-chat" disabled={sending} onClick={() => {
        setMessages([]); setDraft(''); setFailed(false);
      }}>{t.newChat}</button>
      <label className="language">{t.language}
        <select value={language} onChange={e => setLanguage(e.target.value as 'ko' | 'en')}>
          <option value="ko">한국어</option><option value="en">English</option>
        </select>
      </label>
    </aside>
    <main className="chat">
      <header><h2>{t.chat}</h2><span className="mode">{t.fixture}</span></header>
      <section className="messages" aria-label={t.chat} tabIndex={0}>
        {messages.length === 0 && <div className="welcome">
          <h2>{t.heading}</h2>
          <button onClick={() => setDraft(t.chatPrompt)}>{t.exampleChat}</button>
        </div>}
        {messages.map((message, index) => <article key={index}>
          <p className="user-message">{message.prompt}</p>
          <MarkdownAnswer text={message.text} linkErrorLabel={t.linkFailed} />
        </article>)}
        {failed && <p role="alert">{t.runFailed}</p>}
      </section>
      <form className="chat-form" onSubmit={send}>
        <div className="composer">
          <textarea disabled={sending} aria-label={t.placeholder} placeholder={t.placeholder}
            value={draft} maxLength={4000} onChange={e => setDraft(e.target.value)}/>
          <div className="composer-actions">
            <button className="primary send-button" aria-label={t.send} title={t.send} disabled={sending || !draft.trim()}>↑</button>
          </div>
        </div>
      </form>
    </main>
  </div>;
}

createRoot(document.getElementById('root')!).render(<App />);
