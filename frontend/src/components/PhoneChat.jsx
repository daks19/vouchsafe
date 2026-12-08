import React from 'react';
import { Mic, Volume2 } from 'lucide-react';
import { LANGUAGE, istTime } from '../status';

const READ_AS = { arrived: 'arrived', still_coming: 'still coming', never_ordered: 'never ordered', partly_arrived: 'only part came',
                  returned: 'sent back', other_branch: 'another branch', unclear: 'unclear' };

// The case's conversation as the person's phone shows it, so the room sees what happened on the phone.
// Built from the case's own record: what was sent (outbox) and what came back (audit trail).
export default function PhoneChat({ detail: d, channel, demo = true }) {
  if (!d.outbox.length) return null;
  const items = [];
  let sent = 0, who = d.facts.receiver ?? d.outbox[0].to;
  for (const e of d.timeline) {
    if (e.kind === 'shop.asked' || e.kind === 'supplier.messaged') {
      const m = d.outbox[sent++];
      if (m) items.push({ type: 'out', at: e.at, m });
    } else if (e.kind === 'shop.replied') {
      items.push({ type: 'in', at: e.at, text: e.summary, who, voice: d.voice_replies.includes(e.summary) });
    } else if (e.kind === 'reply.understood') {
      items.push({ type: 'note', text: `Read as: ${READ_AS[e.summary] ?? e.summary}` });
    } else if (e.kind === 'cafe.requested') {
      who = d.facts.to;
      items.push({ type: 'note', text: 'The CA asked a JanAI Café helper to check in person' });
    } else if (e.kind === 'bill.received') {
      items.push({ type: 'note', text: 'Bill photo received and matched' });
    }
  }
  const to = d.outbox[d.outbox.length - 1].to, lang = d.outbox[d.outbox.length - 1].lang;
  const assisted = Boolean(d.facts.assisted);
  return (
    <figure className="mx-auto w-full max-w-[380px] rounded-[2rem] border-[6px] border-gray-800 bg-gray-800 shadow-lg" aria-label={`Conversation with ${to}`}>
      <div className="rounded-t-[1.6rem] bg-[#1F5E57] px-4 py-3 text-white">
        <p className="text-sm font-semibold leading-tight">{to}</p>
        <p className="text-xs text-emerald-100">{channel === 'telegram' ? (demo ? 'Telegram · demo chat' : 'Telegram') : 'Simulated channel'} · {LANGUAGE[lang] ?? lang}</p>
      </div>
      <ol className="space-y-2 rounded-b-[1.6rem] bg-[#ECE5DA] px-3 py-4 max-h-[420px] overflow-y-auto">
        {items.map((it, i) => it.type === 'note' ? (
          <li key={i} className="text-center"><span className="inline-block rounded-full bg-white/80 px-3 py-1 text-xs font-semibold text-gray-700">{it.text}</span></li>
        ) : it.type === 'out' ? (
          <li key={i} className="flex justify-end">
            <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-[#D7F2DA] px-3 py-2 text-sm text-gray-900 shadow-sm">
              <p className="whitespace-pre-line [overflow-wrap:anywhere]" lang={it.m.lang.slice(0, 2)}>{it.m.text}</p>
              {it.m.text_en && it.m.text_en !== it.m.text && <p className="mt-1 border-t border-emerald-200 pt-1 text-xs text-gray-600" lang="en">{it.m.text_en}</p>}
              <p className="mt-1 flex items-center justify-end gap-1 text-[11px] text-gray-500">
                {it.m.voice && <><Volume2 className="h-3 w-3" aria-hidden="true" />voice note ·</>} {istTime(it.at).slice(0, 5)}
              </p>
            </div>
          </li>
        ) : (
          <li key={i} className="flex justify-start">
            <div className="max-w-[85%] rounded-2xl rounded-tl-sm bg-white px-3 py-2 text-sm text-gray-900 shadow-sm">
              {assisted && <p className="text-[11px] font-semibold text-[#1F5E57]">{it.who}</p>}
              <p className="[overflow-wrap:anywhere]">{it.text}</p>
              <p className="mt-1 flex items-center justify-end gap-1 text-[11px] text-gray-500">
                {it.voice && <><Mic className="h-3 w-3" aria-hidden="true" />voice reply, transcribed ·</>} {istTime(it.at).slice(0, 5)}
              </p>
            </div>
          </li>
        ))}
        {d.waiting?.type === 'reply' && <li className="text-xs italic text-gray-500">Waiting for a reply…</li>}
      </ol>
    </figure>
  );
}
