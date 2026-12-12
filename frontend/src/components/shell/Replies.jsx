import React, { useEffect, useRef, useState } from 'react';
import { Bell } from 'lucide-react';
import { getToday } from '../../api';
import { istDate, istTime } from '../../status';

// The bell in the header: how many replies from shops and suppliers the CA hasn't looked at yet, on every page.
// "Seen" is the newest reply the CA opened the list on, kept in this browser. It polls what Today polls, slower.
const KEY = 'vs-replies-seen';
const EVERY_MS = 20000;

export default function Replies() {
  const [replies, setReplies] = useState(null);
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState(() => localStorage.getItem(KEY) ?? '');
  const box = useRef(null);
  const btn = useRef(null);

  useEffect(() => {
    let off = false;
    const load = () => { if (!document.hidden) getToday().then((d) => !off && setReplies(d.replies ?? [])).catch(() => {}); };
    load();
    const t = setInterval(load, EVERY_MS);
    return () => { off = true; clearInterval(t); };
  }, []);
  // a click outside or Escape closes it, and Escape returns to the bell
  useEffect(() => {
    if (!open) return undefined;
    const out = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === 'Escape') { setOpen(false); btn.current?.focus(); } };
    document.addEventListener('pointerdown', out);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('pointerdown', out); document.removeEventListener('keydown', esc); };
  }, [open]);

  const list = replies ?? [];
  const fresh = list.filter((r) => r.at > seen).length;
  const toggle = () => {
    if (!open && list.length) {  // looking at them is what clears the badge
      const newest = list.reduce((m, r) => (r.at > m ? r.at : m), '');
      localStorage.setItem(KEY, newest);
      setSeen(newest);
    }
    setOpen(!open);
  };
  return (
    <div ref={box} className="relative">
      <button ref={btn} type="button" onClick={toggle} aria-expanded={open} aria-haspopup="true"
              aria-label={fresh ? `Replies, ${fresh} new` : 'Replies'}
              className="relative grid h-11 w-11 place-items-center rounded-full hover:bg-white/15">
        <Bell aria-hidden="true" className="h-5 w-5" />
        {fresh > 0 && <span aria-hidden="true" className="absolute end-1 top-1 grid h-5 min-w-5 place-items-center rounded-full bg-[var(--stamp)] px-1 text-xs font-bold leading-none text-white tabular-nums">{fresh > 9 ? '9+' : fresh}</span>}
      </button>
      <p role="status" className="sr-only">{fresh ? `${fresh} new ${fresh === 1 ? 'reply' : 'replies'}` : ''}</p>
      {open && (
        <section aria-label="Latest replies" className="absolute end-0 top-full z-40 mt-2 w-[min(24rem,calc(100vw-1.5rem))] rounded-2xl border border-gray-200 bg-white p-2 text-[var(--ink)] shadow-xl">
          {list.length === 0 ? <p className="p-3 text-sm text-gray-700">No replies yet. When a shop or supplier answers, it shows here.</p> : (
            <ul className="divide-y divide-gray-100">
              {list.slice(0, 5).map((r) => (
                <li key={`${r.case_id}:${r.at}`}>
                  <a href={r.link} onClick={() => setOpen(false)} className="block rounded-lg p-3 text-sm hover:bg-gray-50">
                    <span className="block text-gray-900"><b>{r.from}</b> <span className="text-gray-600">· {r.client}{r.invoice_no && ` · ${r.invoice_no}`}</span></span>
                    <span className="mt-0.5 line-clamp-2 block text-gray-900 [overflow-wrap:anywhere]">{r.said}</span>
                    <span className="mt-0.5 block text-xs text-gray-600">{r.how} · {istDate(r.at)} {istTime(r.at).slice(0, 5)}</span>
                  </a>
                </li>
              ))}
            </ul>
          )}
          <a href="#today" onClick={() => setOpen(false)} className="mt-1 block rounded-lg p-3 text-sm font-semibold text-accent-700 underline">All replies on Today</a>
        </section>
      )}
    </div>
  );
}
