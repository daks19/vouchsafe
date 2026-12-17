import React, { useEffect, useState } from 'react';
import { CalendarClock, RotateCcw, MessageSquare, Mic, Square } from 'lucide-react';
import { getSamples } from '../../api';
import useVoiceInput from '../../hooks/useVoiceInput';
import { htmlLang } from '../../status';

// One tap per answer the shop can give, so anyone can play the person at the shop without a phone.
const QUICK = ['Arrived', 'Still coming', 'Never ordered', 'Let me check'];
const QUICK_W4 = ['Sent goods back', 'Discount', "Don't know", 'Let me check'];  // the owner, about a credit note
// What each quick reply does on a case about a portal invoice with no bill (fixed words, no AI).
const AFTER = { Arrived: 'asks the shop for the bill photo', 'Never ordered': 'goes to the CA to decide; nothing is rejected by itself',
                'Still coming': 'checks again later' };

// Rehearsal helpers, clearly marked. On stage the reply comes from the phone instead.
export default function DemoControls({ detail, busy, onDay, onReply, onReset, demo = true }) {
  const [text, setText] = useState('');
  const type = detail?.waiting?.type;
  const lang = detail?.outbox?.at(-1)?.lang;
  const voice = useVoiceInput({ lang: lang || 'en-IN', onText: setText });
  const capturing = voice.phase !== 'idle';
  useEffect(() => { voice.cancel(); setText(''); }, [detail?.case_id, detail?.run, type, voice.cancel]);
  // "Never ordered" is sent in the words of the person asked, from the same recorded replies as the front page
  const [samples, setSamples] = useState([]);
  useEffect(() => { if (demo && type === 'reply') getSamples().then(setSamples).catch(() => {}); }, [demo, type]);
  const own = detail?.workflow === 'W1' ? samples.find((x) => x.lang === lang)?.reply : null;
  const words = (q) => (q === 'Never ordered' && own ? own : q);
  if (!demo && type !== 'reply') return null;  // real mode: only a reply heard by phone (Check again is on the case)
  const btn = 'inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50';
  return (
    <div className="rounded-xl border border-dashed border-gray-300 p-3 space-y-2">
      <p className="text-xs font-bold uppercase tracking-[0.15em] text-gray-500">{demo ? 'Demo' : 'Record a reply'}</p>
      <div className="flex flex-wrap gap-2 items-center">
        {demo && type === 'event' && <button type="button" className={btn} disabled={busy} onClick={onDay}><CalendarClock className="w-3.5 h-3.5" />A day passes</button>}
        {demo && type === 'reply' && (
          <span className="flex flex-wrap gap-1.5" role="group" aria-label="Answer as the person at the shop">
            {(detail.workflow === 'W4' ? QUICK_W4 : QUICK).map((q) => <button key={q} type="button" className={btn} disabled={busy || capturing} onClick={() => onReply(words(q))}>{q}</button>)}
          </span>
        )}
        {demo && type === 'reply' && detail.workflow === 'W1' && (
          <ul className="basis-full space-y-0.5 text-xs text-gray-700">
            {own && lang !== 'en-IN' && <li><b>Never ordered</b> is sent as <span lang={htmlLang(lang)}>“{own}”</span></li>}
            {Object.entries(AFTER).map(([q, what]) => <li key={q}><b>{q}</b> {what}.</li>)}
          </ul>
        )}
        {type === 'reply' && (
          <form className="flex gap-2 flex-1" onSubmit={(e) => { e.preventDefault(); if (capturing || busy || !text.trim()) return; onReply(text); setText(''); }}>
            <input className="form-input-base min-w-0 flex-1" maxLength={500} placeholder={demo ? 'Type a reply as the shop' : 'What the shop said (heard by phone)'} value={text} onChange={(e) => setText(e.target.value)} aria-label="Type a reply as the shop" />
            {voice.available && <button type="button" className={btn} disabled={busy} onClick={voice.toggle} aria-label={capturing ? 'Stop or cancel dictation' : 'Dictate reply'}>{capturing ? <Square className="w-4 h-4" /> : <Mic className="w-4 h-4" />}</button>}
            <button type="submit" className={btn} disabled={busy || capturing || !text.trim()}><MessageSquare className="w-3.5 h-3.5" />Send reply</button>
          </form>
        )}
        {type === 'reply' && (voice.note || capturing) && <p role="status" className="basis-full text-xs text-gray-600">{voice.phase === 'transcribing' ? 'Transcribing…' : capturing ? 'Dictating reply…' : voice.note} {demo ? 'This is a simulated shop reply.' : 'Review before recording the reply.'}</p>}
        {demo && onReset && <button type="button" className={btn} disabled={busy} onClick={onReset}><RotateCcw className="w-3.5 h-3.5" />Reset scenario</button>}
      </div>
    </div>
  );
}
