import React, { useEffect, useRef, useState } from 'react';
import { Loader2, MessageSquareText, Mic, Send, Square, X } from 'lucide-react';
import { call, caseHref, getCases, post, transcribe } from '../../api';
import LiveRegion from '../ui/LiveRegion';
import { suggestFor } from '../../askSuggest';
import { splitHash } from '../../route';
import { LANGUAGE, htmlLang } from '../../status';

// Voice typing: the browser's own speech recognition, so no key and no audio sent by us. Absent in some browsers (Brave
// blocks it), so the microphone shows only where it exists.
// Where the browser has none (Brave) or can't reach it (Linux Chromium builds), the page records up to 12 s and the server
// turns it into text (Sarvam).
const canRecord = () => typeof window !== 'undefined' && !!window.MediaRecorder && !!navigator.mediaDevices?.getUserMedia;
const engine = () => (typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : undefined);
const VOICE_ERROR = {
  'not-allowed': "The microphone is blocked. Allow it from the address bar, or type instead.",
  'service-not-allowed': "Voice typing isn't available in this browser. Type instead.",
  network: "Voice typing needs a connection to the browser's speech service. Type instead.",
  'no-speech': "Didn't hear anything. Try again.",
};

// Ask Vouchsafe: questions about the client on screen, answered from Vouchsafe's own figures (src/gstagent/assistant.py).
export default function Ask({ className }) {  // keyed by the client on screen, so a client change starts a clean log
  const dialog = useRef(null);
  const input = useRef(null);
  const [q, setQ] = useState('');
  const [lang, setLang] = useState('en-IN');
  const [listening, setListening] = useState(false);
  const [voiceNote, setVoiceNote] = useState('');
  const heard = useRef(null);
  const stopVoice = () => heard.current?.abort();
  useEffect(() => stopVoice, []);
  const record = async () => {
    setVoiceNote(''); setListening(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream), chunks = [];
      const stop = setTimeout(() => rec.state === 'recording' && rec.stop(), 12000);
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = async () => {
        clearTimeout(stop); stream.getTracks().forEach((x) => x.stop());
        heard.current = null; setListening(false);
        try {
          const { text } = await transcribe(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }));
          if (text) setQ(text); else setVoiceNote("Didn't catch that. Try again, or type.");
        } catch (e) { setVoiceNote(e.message); }
        input.current?.focus();
      };
      heard.current = { stop: () => rec.state === 'recording' && rec.stop(), abort: () => { clearTimeout(stop); rec.ondataavailable = rec.onstop = null; rec.state === 'recording' && rec.stop(); stream.getTracks().forEach((x) => x.stop()); } };
      rec.start();
    } catch { setListening(false); setVoiceNote(VOICE_ERROR['not-allowed']); }
  };
  const speak = () => {
    if (listening) { heard.current?.stop(); return; }
    if (!engine()) { record(); return; }
    const r = new (engine())();
    let got = false, failed = false;
    r.lang = lang;  // speak in the language the answer comes in
    r.interimResults = true;
    r.onresult = (e) => { got = true; setQ([...e.results].map((x) => x[0].transcript).join(' ').trim()); };
    r.onerror = (e) => {
      failed = true;
      if ((e.error === 'network' || e.error === 'service-not-allowed') && canRecord()) { record(); return; }  // Brave: the browser's service is off
      setVoiceNote(VOICE_ERROR[e.error] ?? 'Voice typing stopped. Type instead.');
    };
    r.onend = () => {  // some browsers end silently when the microphone is refused
      if (failed && canRecord()) return;  // record() carries on
      if (!got && !failed) setVoiceNote("Didn't catch that. Check the microphone is allowed, or type instead.");
      setListening(false); input.current?.focus();
    };
    heard.current = r;
    setVoiceNote('');
    setListening(true);
    r.start();
  };
  const [log, setLog] = useState([]);  // {id, q, a | error} newest last
  const [pending, setPending] = useState(null);  // the question being answered
  const [said, setSaid] = useState('');
  const [about, setAbout] = useState({ name: null, period: null, caseTitle: null });
  const newest = useRef(0);  // only the newest request's reply counts
  const end = useRef(null);

  const open = () => {
    if (!dialog.current.open) dialog.current.showModal();
    setTimeout(() => input.current?.focus());
    // who and what is on screen: the client and month, and the case if one is open
    const path = splitHash(window.location.hash).path;
    const open = /^case\/\d+\//.test(path) ? decodeURIComponent(path.split('/').slice(2).join('/')) : null;
    call('/api/settings').then((d) => setAbout((x) => ({ ...x, name: d.business.trade_name || d.business.legal_name, period: `${d.business.period.slice(0, 2)}-${d.business.period.slice(2)}` }))).catch(() => {});
    if (open) getCases().then((d) => setAbout((x) => ({ ...x, caseTitle: d.cases.find((c) => c.case_id === open)?.title ?? null }))).catch(() => {});
    else setAbout((x) => ({ ...x, caseTitle: null }));
  };
  const send = async (text) => {
    const question = text.trim();
    if (!question || pending) return;
    const id = ++newest.current;
    setPending(question); setSaid('');
    try {
      const a = await post('/api/ask', { question, lang });
      if (id !== newest.current) return;
      setLog((l) => [...l, { id, q: question, a }]);
      setSaid(a.text.split('\n')[0]);
      setQ('');
    } catch (e) {
      if (id !== newest.current) return;
      setLog((l) => [...l, { id, q: question, error: e.message }]);
      setQ(question);  // keep the words so they can be sent again
    } finally {
      if (id === newest.current) setPending(null);
      input.current?.focus();
      setTimeout(() => end.current?.scrollIntoView({ block: 'nearest' }));
    }
  };
  const retry = (x) => { setLog((l) => l.filter((y) => y.id !== x.id)); send(x.q); };
  const here = splitHash(window.location.hash).path.split('/')[0];
  const suggestions = suggestFor(here, about.caseTitle);

  return (
    <>
      <button type="button" onClick={open} className={className}>
        <MessageSquareText aria-hidden="true" className="h-4 w-4" /><span>Ask</span>
      </button>
      <dialog ref={dialog} onClose={stopVoice} aria-labelledby="ask-title" className="m-0 ml-auto flex h-dvh max-h-dvh w-[min(30rem,100vw)] flex-col p-0 shadow-xl backdrop:bg-black/30 [&:not([open])]:hidden">
        <div className="flex items-start justify-between gap-3 border-b border-gray-200 p-4">
          <div>
            <h2 id="ask-title" className="text-lg font-bold text-gray-900">Ask about {about.name ?? 'this client'}{about.period && `, ${about.period}`}</h2>
            <p className="text-sm text-gray-600">Answers come only from this client's figures. It can't file, pay or send.</p>
          </div>
          <button type="button" aria-label="Close" onClick={() => dialog.current.close()}
                  className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-gray-400 hover:bg-gray-50"><X aria-hidden="true" className="h-4 w-4" /></button>
        </div>
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          <LiveRegion text={said} />
          {log.length === 0 && (
            <div className="space-y-2">
              <p className="text-sm font-semibold text-gray-800">Try:</p>
              <ul className="flex flex-wrap gap-2">
                {suggestions.map((s) => (
                  <li key={s}><button type="button" onClick={() => send(s)} disabled={Boolean(pending)}
                    className="min-h-9 rounded-full border border-gray-300 bg-white px-3 text-left text-sm text-gray-800 hover:border-accent-500 hover:bg-accent-50">{s}</button></li>
                ))}
              </ul>
            </div>
          )}
          {log.map((x) => (
            <div key={x.id} className="space-y-2">
              <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-accent-600 px-3 py-2 text-sm text-white">{x.q}</p>
              {x.error ? (
                <p role="alert" className="flex flex-wrap items-center gap-3 rounded-lg bg-red-50 p-3 text-sm text-red-800">
                  <span>{x.error}</span>
                  <button type="button" onClick={() => retry(x)} disabled={Boolean(pending)} className="min-h-8 rounded-lg border border-red-300 bg-white px-3 font-semibold text-red-900">Retry</button>
                </p>) : (
                <div className="max-w-[95%] space-y-2 rounded-2xl rounded-bl-sm border border-gray-200 bg-white p-3">
                  <p lang={htmlLang(x.a.lang)} className="whitespace-pre-line text-sm text-gray-900">{x.a.text}</p>
                  {x.a.rows && (
                    <table className="w-full text-sm">
                      <caption className="sr-only">The same answer as a table</caption>
                      <thead className="text-left text-xs text-gray-700"><tr>{x.a.rows.columns.map((c, j) => <th key={c} scope="col" className={`py-1 pr-2 font-semibold ${j === x.a.rows.columns.length - 1 ? 'text-right' : ''}`}>{c}</th>)}</tr></thead>
                      <tbody>
                        {x.a.rows.rows.map((r, k) => (
                          <tr key={k} className={`border-t border-gray-100 align-top ${String(r[0]).startsWith('Total') ? 'font-semibold' : ''}`}>
                            {r.map((v, j) => {
                              const last = j === r.length - 1, href = x.a.rows.hrefs[k];
                              return <td key={j} className={`py-1 pr-2 ${last ? 'text-right tabular-nums' : ''}`}>
                                {j === 0 && href ? <a href={href} onClick={() => dialog.current.close()} className="font-semibold text-accent-700 underline">{v}</a> : v}</td>;
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                  {x.a.intent === 'needs_me' && x.a.rows && (
                    <a href="#cases?show=you" onClick={() => dialog.current.close()} className="inline-flex min-h-8 items-center text-sm font-semibold text-accent-700 underline">Show these on Cases</a>
                  )}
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
                  <p className="text-xs text-gray-700">
                    {x.a.sources?.length > 0
                      ? <>Sources: {x.a.sources.map((src, j) => <React.Fragment key={src.href}>{j > 0 && ', '}<a href={src.href} onClick={() => dialog.current.close()} className="font-semibold text-accent-700 underline">{src.label}</a></React.Fragment>)}.</>
                      : 'No source record backs this answer.'}
                    {' '}Answered in {LANGUAGE[x.a.lang] ?? x.a.lang}.
                  </p>
                  <p className="text-xs text-gray-600">From Vouchsafe's figures; {x.a.answered_by ?? (x.a.live ? 'the AI only picked which question this was' : 'matched by keywords')}.{x.a.note ? ` ${x.a.note}` : ''}</p>
                </div>
              )}
            </div>
          ))}
          {pending && <p className="inline-flex items-center gap-2 text-sm text-gray-600"><Loader2 aria-hidden="true" className="h-4 w-4 animate-spin motion-reduce:animate-none" />Working out the answer…</p>}
          <div ref={end} />
        </div>
        <form className="space-y-2 border-t border-gray-200 p-4" onSubmit={(e) => { e.preventDefault(); send(q); }}>
          <div className="flex gap-2">
            <label htmlFor="ask-q" className="sr-only">Your question</label>
            <input id="ask-q" ref={input} value={q} onChange={(e) => setQ(e.target.value)} maxLength={500}
                   placeholder={listening ? 'Listening…' : "Ask about this client's month"} className="form-input-base min-w-0 flex-1" />
            {(engine() || canRecord()) && (
              <button type="button" onClick={speak} aria-pressed={listening} aria-label={listening ? 'Stop listening' : 'Speak your question'}
                      className={`inline-flex min-h-10 min-w-10 items-center justify-center rounded-lg border px-2.5 ${listening ? 'border-accent-800 bg-accent-800 text-white' : 'border-gray-300 bg-white text-gray-800 hover:bg-gray-50'}`}>
                {listening ? <Square aria-hidden="true" className="h-4 w-4" /> : <Mic aria-hidden="true" className="h-4 w-4" />}
              </button>
            )}
            <button type="submit" disabled={Boolean(pending) || !q.trim()} aria-label="Ask"
                    className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-accent-600 px-3 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-50">
              <Send aria-hidden="true" className="h-4 w-4" />
            </button>
          </div>
          <div className="flex items-center justify-between gap-3">
            <p role="status" className="min-w-0 text-xs text-gray-700">{voiceNote}</p>
            <label className="flex shrink-0 items-center gap-1.5 text-xs text-gray-600">Answer in
              <select value={lang} onChange={(e) => setLang(e.target.value)} className="rounded border-0 bg-transparent py-0.5 pe-1 text-xs font-semibold text-gray-700 hover:underline">
                {Object.entries(LANGUAGE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
          </div>
        </form>
      </dialog>
    </>
  );
}
