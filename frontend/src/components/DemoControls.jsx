import React, { useState } from 'react';
import { CalendarClock, RefreshCw, RotateCcw, MessageSquare } from 'lucide-react';

// One tap per answer the shop can give, so anyone can play the person at the shop without a phone.
const QUICK = ['Arrived', 'Still coming', 'Never ordered', 'Let me check'];

// Rehearsal helpers, clearly marked. On stage the reply comes from the phone instead.
export default function DemoControls({ detail, busy, onDay, onCheck, onReply, onReset, demo = true }) {
  const [text, setText] = useState('');
  const type = detail?.waiting?.type;
  if (!demo && type !== 'reply' && type !== 'event') return null;  // real mode: a reply heard by phone, Check again
  const btn = 'inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50';
  return (
    <div className="rounded-xl border border-dashed border-gray-300 p-3 space-y-2">
      <p className="text-xs font-bold uppercase tracking-[0.15em] text-gray-500">{demo ? 'Demo' : type === 'event' ? 'Supplier' : 'Record a reply'}</p>
      <div className="flex flex-wrap gap-2 items-center">
        {demo && type === 'event' && <button type="button" className={btn} disabled={busy} onClick={onDay}><CalendarClock className="w-3.5 h-3.5" />A day passes</button>}
        {type === 'event' && <button type="button" className={btn} disabled={busy} onClick={onCheck}><RefreshCw className="w-3.5 h-3.5" />Check again</button>}
        {demo && type === 'reply' && (
          <span className="flex flex-wrap gap-1.5" role="group" aria-label="Answer as the person at the shop">
            {QUICK.map((q) => <button key={q} type="button" className={btn} disabled={busy} onClick={() => onReply(q)}>{q}</button>)}
          </span>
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
