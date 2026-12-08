import React, { useRef, useState } from 'react';
import { Loader2, MessageSquareText, Send, X } from 'lucide-react';
import { post } from '../api';
import { LANGUAGE, htmlLang } from '../status';

const SUGGEST = ['How much GST is in question?', 'How much can we claim this month?', 'What needs me now?',
  'Which bills are missing in GSTR-2B?', 'When is the next return due?'];

// Ask Vouchsafe: questions about the client on screen, answered from Vouchsafe's own figures (src/gstagent/assistant.py).
export default function Ask({ className }) {
  const dialog = useRef(null);
  const input = useRef(null);
  const [q, setQ] = useState('');
  const [lang, setLang] = useState('en-IN');
  const [log, setLog] = useState([]);  // {q, a} newest last
  const [busy, setBusy] = useState(false);

  const open = () => { if (!dialog.current.open) dialog.current.showModal(); setTimeout(() => input.current?.focus()); };
  const send = async (text) => {
    const question = text.trim();
    if (!question || busy) return;
    setBusy(true); setQ('');
    try {
      const a = await post('/api/ask', { question, lang });
      setLog((l) => [...l, { q: question, a }]);
    } catch (e) {
      setLog((l) => [...l, { q: question, error: e.message }]);
    } finally {
      setBusy(false);
      input.current?.focus();
    }
  };

  return (
    <>
      <button type="button" onClick={open} className={className}>
        <MessageSquareText aria-hidden="true" className="h-4 w-4" /><span>Ask</span>
      </button>
      <dialog ref={dialog} aria-labelledby="ask-title" className="m-0 ml-auto flex h-dvh max-h-dvh w-[min(30rem,100vw)] flex-col p-0 shadow-xl backdrop:bg-black/30 [&:not([open])]:hidden">
        <div className="flex items-start justify-between gap-3 border-b border-gray-200 p-4">
          <div>
            <h2 id="ask-title" className="text-lg font-bold text-gray-900">Ask Vouchsafe</h2>
            <p className="text-sm text-gray-600">Answers come only from this client's figures. It can't file, pay or send.</p>
          </div>
          <button type="button" aria-label="Close" onClick={() => dialog.current.close()}
                  className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-gray-400 hover:bg-gray-50"><X aria-hidden="true" className="h-4 w-4" /></button>
        </div>
        <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
          {log.length === 0 && (
            <div className="space-y-2">
              <p className="text-sm font-semibold text-gray-800">Try:</p>
              <ul className="flex flex-wrap gap-2">
                {SUGGEST.map((s) => (
                  <li key={s}><button type="button" onClick={() => send(s)} disabled={busy}
                    className="min-h-9 rounded-full border border-gray-300 bg-white px-3 text-left text-sm text-gray-800 hover:border-accent-500 hover:bg-accent-50">{s}</button></li>
                ))}
              </ul>
            </div>
          )}
          {log.map((x, i) => (
            <div key={i} className="space-y-2">
              <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-accent-600 px-3 py-2 text-sm text-white">{x.q}</p>
              {x.error ? <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{x.error}</p> : (
                <div className="max-w-[95%] space-y-2 rounded-2xl rounded-bl-sm border border-gray-200 bg-white p-3">
                  <p lang={htmlLang(x.a.lang)} className="whitespace-pre-line text-sm text-gray-900">{x.a.text}</p>
                  {x.a.links.length > 0 && (
                    <ul className="flex flex-wrap gap-2">
                      {x.a.links.map((l) => (
                        <li key={l.href}><a href={l.href} onClick={() => dialog.current.close()}
                          className="inline-flex min-h-8 items-center rounded-lg border border-accent-300 px-2.5 text-sm font-semibold text-accent-800 underline hover:bg-accent-50">{l.label}</a></li>
                      ))}
                    </ul>
                  )}
                  {x.a.suggest?.length > 0 && (
                    <ul className="flex flex-wrap gap-2">
                      {x.a.suggest.map((s) => <li key={s}><button type="button" onClick={() => send(s)} className="min-h-8 rounded-full border border-gray-300 px-2.5 text-sm text-gray-800 hover:bg-gray-50">{s}</button></li>)}
                    </ul>
                  )}
                  <p className="text-xs text-gray-600">From Vouchsafe's figures{x.a.live ? '; the AI only picked which question this was' : '; matched by keywords'}.{x.a.note ? ` ${x.a.note}` : ''}</p>
                </div>
              )}
            </div>
          ))}
          {busy && <p className="inline-flex items-center gap-2 text-sm text-gray-600"><Loader2 aria-hidden="true" className="h-4 w-4 animate-spin motion-reduce:animate-none" />Working out the answer…</p>}
        </div>
        <form className="space-y-2 border-t border-gray-200 p-4" onSubmit={(e) => { e.preventDefault(); send(q); }}>
          <div className="flex gap-2">
            <label htmlFor="ask-q" className="sr-only">Your question</label>
            <input id="ask-q" ref={input} value={q} onChange={(e) => setQ(e.target.value)} maxLength={500}
                   placeholder="Ask about this client's month" className="form-input-base min-w-0 flex-1" />
            <button type="submit" disabled={busy || !q.trim()} aria-label="Ask"
                    className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-accent-600 px-3 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-50">
              <Send aria-hidden="true" className="h-4 w-4" />
            </button>
          </div>
          <label className="flex items-center gap-2 text-sm text-gray-700">Answer in
            <select value={lang} onChange={(e) => setLang(e.target.value)} className="form-input-base w-auto py-1 text-sm">
              {Object.entries(LANGUAGE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
        </form>
      </dialog>
    </>
  );
}
