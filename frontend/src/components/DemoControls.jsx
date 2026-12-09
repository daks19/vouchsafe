import React, { useState } from 'react';
import { CalendarClock, RotateCcw, MessageSquare } from 'lucide-react';

// One tap per answer the shop can give, so anyone can play the person at the shop without a phone.
const QUICK = ['Arrived', 'Still coming', 'Never ordered', 'Let me check'];
// What each quick reply does on a case about a portal invoice with no bill (fixed words, no AI).
const AFTER = { Arrived: 'asks the shop for the bill photo', 'Never ordered': 'goes to the CA to decide; nothing is rejected by itself',
                'Still coming': 'checks again later' };

// Rehearsal helpers, clearly marked. On stage the reply comes from the phone instead.
export default function DemoControls({ detail, busy, onDay, onReply, onReset, demo = true }) {
  const [text, setText] = useState('');
  const type = detail?.waiting?.type;
  if (!demo && type !== 'reply') return null;  // real mode: only a reply heard by phone (Check again is on the case)
  const btn = 'inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50';
  return (
    <div className="rounded-xl border border-dashed border-gray-300 p-3 space-y-2">
      <p className="text-xs font-bold uppercase tracking-[0.15em] text-gray-500">{demo ? 'Demo' : 'Record a reply'}</p>
      <div className="flex flex-wrap gap-2 items-center">
        {demo && type === 'event' && <button type="button" className={btn} disabled={busy} onClick={onDay}><CalendarClock className="w-3.5 h-3.5" />A day passes</button>}
        {demo && type === 'reply' && (
          <span className="flex flex-wrap gap-1.5" role="group" aria-label="Answer as the person at the shop">
            {QUICK.map((q) => <button key={q} type="button" className={btn} disabled={busy} onClick={() => onReply(q)}>{q}</button>)}
          </span>
        )}
        {demo && type === 'reply' && detail.workflow === 'W1' && (
          <ul className="basis-full space-y-0.5 text-xs text-gray-700">
            {Object.entries(AFTER).map(([q, what]) => <li key={q}><b>{q}</b> {what}.</li>)}
          </ul>
        )}
        {type === 'reply' && (
          <form className="flex gap-2 flex-1" onSubmit={(e) => { e.preventDefault(); onReply(text); setText(''); }}>
            <input className="form-input-base flex-1" placeholder={demo ? 'Type a reply as the shop' : 'What the shop said (heard by phone)'} value={text} onChange={(e) => setText(e.target.value)} aria-label="Type a reply as the shop" />
            <button type="submit" className={btn} disabled={busy || !text.trim()}><MessageSquare className="w-3.5 h-3.5" />Send reply</button>
          </form>
        )}
        {demo && <button type="button" className={btn} disabled={busy} onClick={onReset}><RotateCcw className="w-3.5 h-3.5" />Reset scenario</button>}
      </div>
    </div>
  );
}
