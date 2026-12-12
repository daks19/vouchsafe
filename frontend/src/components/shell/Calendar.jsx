import React, { useEffect, useRef, useState } from 'react';
import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react';
import { call, clientOnScreen, route } from '../../api';
import { merge } from './calendarDates';

// The header's calendar: the next due date on the button; open, a month with every filing date marked and the list
// under it. Two sources: this client's filing calendar (every form) and the practice's GSTR-3B dates across clients.
const WEEK = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const MONTH = (y, m) => new Date(Date.UTC(y, m, 1)).toLocaleDateString('en-IN', { month: 'long', year: 'numeric', timeZone: 'UTC' });
const short = (iso) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: 'UTC' });
const left = (n) => (n < 0 ? `${-n} day${n === -1 ? '' : 's'} ago` : n === 0 ? 'today' : `in ${n} day${n === 1 ? '' : 's'}`);

export default function Calendar() {
  const client = clientOnScreen();
  const [rows, setRows] = useState(null);
  const [today, setToday] = useState(null);
  const [b, setB] = useState(null);
  const [shown, setShown] = useState(null);  // [year, month] on screen
  const pop = useRef(null);
  const btn = useRef(null);
  const [mine, setMine] = useState(null);
  const [practice, setPractice] = useState(null);  // every client's GSTR-3B dates: a heavy call, fetched on first open
  useEffect(() => {
    setPractice(null);
    Promise.all([call('/api/deadlines').catch(() => null), call('/api/settings').catch(() => null)])
      .then(([m, s]) => {
        setMine(m);
        setB(s?.business ?? null);
        const t = m?.today ?? new Date().toISOString().slice(0, 10);
        setToday(t);
        setShown((x) => x ?? [Number(t.slice(0, 4)), Number(t.slice(5, 7)) - 1]);
      });
  }, [client]);
  useEffect(() => { setRows(merge(mine, practice)); }, [mine, practice]);
  // the panel sits under its button, its right edge on the button's; the practice's dates load on first open
  useEffect(() => {
    const p = pop.current;
    let asked = false;
    const on = (e) => {
      if (e.newState !== 'open') return;
      const r = btn.current.getBoundingClientRect();
      Object.assign(p.style, { top: `${r.bottom + 8}px`, left: `${Math.max(8, r.right - p.offsetWidth)}px` });
      if (!asked) { asked = true; call('/api/today').then((d) => setPractice(d.deadlines)).catch(() => {}); }
    };
    p.addEventListener('toggle', on);
    return () => p.removeEventListener('toggle', on);
  }, [client]);

  const next = rows?.find((r) => r.days >= 0);
  const period = b?.period.replace(/^(\d\d)(\d{4})$/, '$1-$2');
  const [y, m] = shown ?? [0, 0];
  const first = (new Date(Date.UTC(y, m, 1)).getUTCDay() + 6) % 7;  // Monday first
  const days = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
  const iso = (d) => `${y}-${String(m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
  const on = (d) => rows?.filter((r) => r.date === iso(d)) ?? [];
  const inMonth = rows?.filter((r) => r.date.startsWith(iso(1).slice(0, 7))) ?? [];
  const move = (k) => setShown(([yy, mm]) => [yy + Math.floor((mm + k) / 12), (mm + k + 12) % 12]);

  return (
    <>
      <button ref={btn} type="button" popoverTarget="calendar" aria-label={next ? `Calendar. Next: ${next.what}, ${short(next.date)}, ${left(next.days)}` : 'Calendar'}
              className="flex h-11 items-center gap-2.5 rounded-full px-3 text-left hover:bg-white/15">
        <CalendarDays aria-hidden="true" className="h-5 w-5 shrink-0" />
        {next && <span className="hidden flex-col leading-tight lg:flex">
          <span className="text-xs opacity-80">Next due {left(next.days)}</span>
          <span className="text-sm font-semibold">{next.what.split(' for ')[0]} · {short(next.date)}</span>
        </span>}
      </button>
      <div ref={pop} id="calendar" popover="auto" aria-label="Calendar of filing dates"
           className="m-0 w-[min(24rem,94vw)] rounded-2xl border border-gray-200 bg-white p-4 text-gray-900 shadow-xl">
        <div className="flex items-center justify-between">
          <button type="button" aria-label="Previous month" onClick={() => move(-1)} className="grid h-9 w-9 place-items-center rounded-full hover:bg-gray-100"><ChevronLeft aria-hidden="true" className="h-4 w-4" /></button>
          <p className="font-display text-lg font-bold">{shown && MONTH(y, m)}</p>
          <button type="button" aria-label="Next month" onClick={() => move(1)} className="grid h-9 w-9 place-items-center rounded-full hover:bg-gray-100"><ChevronRight aria-hidden="true" className="h-4 w-4" /></button>
        </div>
        <div className="mt-2 grid grid-cols-7 text-center text-xs text-gray-600" aria-hidden="true">{WEEK.map((w) => <span key={w} className="py-1">{w}</span>)}</div>
        <div className="grid grid-cols-7 gap-y-1 text-center text-sm" aria-hidden="true">
          {Array.from({ length: first }, (_, i) => <span key={`x${i}`} />)}
          {Array.from({ length: days }, (_, i) => {
            const d = i + 1, here = on(d), isToday = iso(d) === today;
            return (
              <span key={d} title={here.map((r) => `${r.what}: ${r.who}`).join('\n') || undefined}
                    className={`mx-auto grid h-9 w-9 place-items-center rounded-full ${isToday ? 'ring-2 ring-[var(--ink)]' : ''} ${here.length ? (here.some((r) => r.days < 0) ? 'bg-gray-200 text-gray-600 line-through' : 'bg-[var(--ink)] font-bold text-[var(--paper)]') : ''}`}>{d}</span>
            );
          })}
        </div>
        <ul className="mt-3 max-h-56 divide-y divide-gray-100 overflow-y-auto border-t border-gray-200 text-sm" aria-label={`Filing dates in ${shown ? MONTH(y, m) : ''}`}>
          {inMonth.map((r) => (
            <li key={r.date + r.what + r.who}>
              <a href={r.href} onClick={() => pop.current.hidePopover()} className="flex items-baseline gap-3 py-2 hover:bg-gray-50">
                <span className="w-14 shrink-0 font-semibold tabular-nums">{short(r.date)}</span>
                <span className="min-w-0 flex-1"><span className="block font-semibold">{r.what}</span><span className="block text-gray-600">{r.who}</span></span>
                <span className={`shrink-0 text-xs ${r.days >= 0 && r.days <= 7 ? 'font-semibold text-gray-900' : 'text-gray-600'}`}>{left(r.days)}</span>
              </a>
            </li>
          ))}
          {rows && !inMonth.length && <li className="py-3 text-gray-600">No filing dates this month.</li>}
        </ul>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-gray-200 pt-3 text-sm">
          {b && <a href="#settings" onClick={() => pop.current.hidePopover()} className="text-gray-600 hover:underline">Period {period} · messages in {b.language}</a>}
          <span className="flex gap-3">
            <a href={route('/api/deadlines.ics')} download className="font-semibold underline">Add to my calendar</a>
            <a href="#deadlines" onClick={() => pop.current.hidePopover()} className="font-semibold underline">All dates</a>
          </span>
        </div>
      </div>
    </>
  );
}
