import React, { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { flushSync } from 'react-dom';
import { MessageSquareText } from 'lucide-react';
import { clientPageHref, getToday } from '../../api';
import { istDate, istTime } from '../../status';
import { routeFor, safeDecode, setHashParam, splitHash } from '../../route';
import Headline from '../../components/ui/Headline';
import { NextLink } from '../shared';

const POLL_MS = 10000;

// Run a screen update as a view transition, where the browser has them and the person hasn't asked for less motion.
export function transition(update) {
  if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return update();
  // a newer transition cuts this one short (a page change, then its case loads): the screen is still right
  document.startViewTransition(() => flushSync(update)).ready.catch(() => {});
}
// One hashchange listener for the whole app, so a page change is one transition, not one per component.
const listeners = new Set();
let current = window.location.hash;
const pageOf = (h) => routeFor(h, false) ?? 'landing';
window.addEventListener('hashchange', () => {
  const before = current;
  current = window.location.hash;
  const notify = () => listeners.forEach((f) => f());
  // A new page slides in. Case selection swaps the detail pane in place.
  const path = (h) => splitHash(h).path;
  const moved = pageOf(before) !== pageOf(current) || (path(before) !== path(current) && !current.startsWith('#case/'));
  if (moved) transition(notify); else notify();
});
const subscribe = (f) => { listeners.add(f); return () => listeners.delete(f); };

// The page address: '#today', or '#case/<client id>/<case id>' to open one case (client 0 in the demo).
export function useHash() {
  return useSyncExternalStore(subscribe, () => current);
}
export function caseFromHash() {
  const m = window.location.hash.match(/^#case\/(\d+)\/([^?]*)/);
  return m && { client: Number(m[1]), case: safeDecode(m[2]) || null };
}

const day = (iso) => new Date(`${iso}T00:00:00+05:30`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });
const inDays = (n) => (n === 0 ? 'today' : n > 0 ? `in ${n} day${n === 1 ? '' : 's'}` : `${-n} day${n === -1 ? '' : 's'} ago`);
const cases = (n) => `${n} case${n === 1 ? '' : 's'}`;
const names = (xs) => (xs.length <= 3 ? xs.join(', ') : `${xs.slice(0, 3).join(', ')} and ${xs.length - 3} more`);

// The queue's views: who has to act. 'week' narrows the CA's own list to the returns due soon.
const VIEWS = {
  you: { title: 'Needs your decision', empty: 'Nothing needs you right now. When a draft is ready or a case comes back to you, it shows here.' },
  shop: { title: 'Waiting for shop', empty: 'No case waits on a shop. Questions you approve show here until the shop answers.' },
  supplier: { title: 'Waiting for supplier', empty: 'No case waits on a supplier.' },
  week: { title: 'Needs your decision, GSTR-3B due this week', empty: 'No GSTR-3B is due in the next 7 days.' },
};
const COUNTED = { you: 'need you', shop: 'wait on the shop', supplier: 'wait on the supplier' };

const button = 'inline-flex min-h-10 items-center justify-center whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600';

// What happened, without the instruction in front of it ("Approve the message to …: "): the button says what to do.
const happened = (reason) => { const why = reason.startsWith('A step failed') ? reason : reason.slice(reason.indexOf(': ') + 2); return why[0].toUpperCase() + why.slice(1); };

// One row answers: which invoice, what happened, and what can I do. The heading above says who acts next.
function Row({ title, sub, amount, label, href, action }) {
  return (
    <li className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 px-4 py-3 sm:grid-cols-[minmax(0,1fr)_7rem_12.5rem] sm:px-5">
      <div className="min-w-0">
        <p className="text-sm font-semibold text-gray-900">{title}</p>
        <p className="text-sm text-gray-600">{sub}</p>
      </div>
      <p className="text-right">{amount && <><span className="block font-display text-lg font-bold leading-tight tabular-nums text-gray-900">{amount}</span><span className="block text-xs text-gray-600">{label}</span></>}</p>
      {href && <a href={href} className={`${button} col-span-2 border border-gray-300 bg-white text-gray-800 hover:bg-gray-50 sm:col-span-1`}>{action}</a>}
    </li>
  );
}

const CaseRow = ({ x }) => (
  <Row href={x.link} action={x.action}
       title={x.invoice_no ? <><span className="font-mono text-accent-700">{x.invoice_no}</span>{x.supplier && ` · ${x.supplier}`}</> : x.supplier}
       sub={`${x.client}. ${happened(x.reason)}`} amount={x.amount_text} label={x.amount_label} />
);

// items arrive most urgent first; rows that share a due date sit under one heading
const byDue = (items) => items.reduce((groups, x) => {
  const last = groups.at(-1);
  if (last && last.days === x.days_left) last.rows.push(x); else groups.push({ days: x.days_left, rows: [x] });
  return groups;
}, []);

function Rows({ items }) {
  return byDue(items).map((g) => (
    <React.Fragment key={g.days ?? 'none'}>
      {g.days != null && <h3 className={`border-y border-gray-200 bg-gray-50 px-4 py-2 font-display text-sm font-bold sm:px-5 ${g.days <= 7 ? 'text-[var(--stamp)]' : 'text-gray-700'}`}>GSTR-3B due {g.days === 1 ? 'tomorrow' : inDays(g.days)} · {cases(g.rows.length)}</h3>}
      <ul className="stagger divide-y divide-gray-100">{g.rows.map((x) => <CaseRow key={`${x.client_id}:${x.case_id}`} x={x} />)}</ul>
    </React.Fragment>
  ));
}

// The CA's first screen each morning: what needs them now across every client.
export default function Today({ demo }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useHash();  // a Back or a link re-renders; setHashParam below re-renders through tick
  const params = splitHash(window.location.hash).params;
  const asked = params.get('show');
  const view = VIEWS[asked] ? asked : null;  // null: everything, the CA's own list first
  const only = Number(params.get('c')) || null;  // one client's rows ('client' would switch the workspace)
  const [, setTick] = useState(0);
  const set = (k, v) => { setHashParam(k, v ?? '', ''); setTick((n) => n + 1); };
  const heading = useRef(null);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, []);
  const load = useCallback(() => getToday().then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message)), []);
  useEffect(() => {
    load();
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [load]);

  const week = new Set(data?.due_this_week ?? []);
  const every = data ? [...data.needs_you, ...data.waiting] : [];
  const clients = [...new Map(every.map((x) => [x.client_id, x.client])).entries()].sort((a, b) => a[1].localeCompare(b[1]));
  const mine = (x) => !only || x.client_id === only;
  const lists = {
    you: (data?.needs_you ?? []).filter(mine),
    shop: (data?.waiting ?? []).filter((x) => x.waits_on === 'shop' && mine(x)),
    supplier: (data?.waiting ?? []).filter((x) => x.waits_on === 'supplier' && mine(x)),
  };
  lists.week = lists.you.filter((x) => week.has(x.client));
  const chosen = only && (every.find((x) => x.client_id === only) ?? null);
  const due = chosen && data.deadlines.find((d) => d.clients.includes(chosen.client));
  const unopened = (data?.counted_only ?? []).filter((c) => c.waiting === null);
  const counted = (key) => (data?.counted_only ?? []).filter((c) => c.waiting?.[key] > 0);
  const next = data?.deadlines.find((d) => d.days_left >= 0);
  const key = view === 'week' ? 'you' : view ?? 'you';
  const nextDecision = (view === 'week' ? lists.week : lists.you)[0];
  const link = 'font-semibold text-accent-700 underline';

  return (
    <div className="min-h-screen">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-gray-200 bg-white px-4 py-3 sm:px-6">
        <h1 ref={heading} tabIndex={-1} className="text-[1.75rem] font-bold leading-tight tracking-tight text-gray-900 focus:outline-none">Today</h1>
        {data && <p className="text-sm text-gray-600">
          {day(data.today)}{demo && ' (demo date)'}
        </p>}
      </header>
      {error && <p role="alert" className="flex flex-wrap items-center gap-3 bg-red-50 px-6 py-2 text-sm text-red-700">{error}
        <button type="button" onClick={load} className="font-semibold underline">Try again</button></p>}
      <main className="mx-auto w-full max-w-6xl space-y-5 px-4 py-6 sm:px-6" aria-busy={!data && !error}>
        {data ? (() => {
          const by = new Set(lists.you.map((x) => x.client)).size;
          const d = only ? due : next;
          const when = d && (d.days_left === 0 ? 'today' : d.days_left === 1 ? 'tomorrow' : `in ${d.days_left} days`);
          const lead = `${lists.you.length ? `${lists.you.length} decision${lists.you.length === 1 ? '' : 's'} wait${lists.you.length === 1 ? 's' : ''} for you${only ? '' : ` across ${by} client${by === 1 ? '' : 's'}`}.` : 'Nothing waits for your decision.'}${
            d ? ` GSTR-3B is due ${when}${only ? '' : ` for ${d.clients.length} client${d.clients.length === 1 ? '' : 's'}`}.` : ''}`;
          return (
            // the counts per person are on the buttons below, once
            <Headline eyebrow={only ? `${chosen?.client ?? 'This client'} · open cases` : `Your practice · ${data.scope.clients} clients`} lead={lead}
              action={nextDecision ? (
                <div>
                  <NextLink href={nextDecision.link}>{nextDecision.action}</NextLink>
                  <p className="mt-1.5 text-xs text-gray-600">{nextDecision.client} · {nextDecision.invoice_no ?? nextDecision.supplier}</p>
                </div>
              ) : <NextLink href={clientPageHref('return-pack', only ? { client: only } : {})}>Open return pack</NextLink>} />
          );
        })() : !error && <div role="status" className="card flex min-h-28 items-center gap-3 px-5 py-4 text-sm text-gray-700">
          <span className="skeleton h-9 w-9 shrink-0 rounded-lg" aria-hidden="true" />Loading case priorities and filing deadlines…
        </div>}
        {/* the client and period sit above the rows they control */}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <label className="flex items-center gap-2 text-sm font-semibold text-gray-800">Client
            <select className="form-input-base w-auto py-1.5" value={only ?? ''} onChange={(e) => set('c', e.target.value)}>
              <option value="">All clients</option>
              {clients.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          </label>
          {chosen && <p className="flex flex-wrap items-center gap-x-4 text-sm text-gray-700">
            {chosen.period && <span>Period {chosen.period.slice(0, 2)}-{chosen.period.slice(2)}{due && `, GSTR-3B due ${day(due.date)}`}</span>}
            <a className={link} href={`#reconcile?client=${only}`}>Reconciliation</a><a className={link} href={`#return-pack?client=${only}`}>Return pack</a>
          </p>}
        </div>
        {/* one swipeable row on a phone, so the first decision stays near the top */}
        <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0 max-sm:[mask-image:linear-gradient(to_right,#000_calc(100%-1.75rem),transparent)]" role="group" aria-labelledby="show-h">
          <span id="show-h" className="flex shrink-0 items-center text-sm font-semibold text-gray-800">Cases</span>
          {[[null, 'Everything'], ['you', 'Needs your decision'], ['week', 'Due this week'], ['shop', 'Waiting for shop'], ['supplier', 'Waiting for supplier']].map(([k, label]) => (
            <button key={label} type="button" aria-pressed={view === k} onClick={() => set('show', k)}
                    className={`min-h-10 shrink-0 whitespace-nowrap rounded-full border px-3 text-sm font-semibold ${view === k ? 'border-accent-800 bg-accent-800 text-white' : 'border-gray-400 bg-white text-gray-800 hover:bg-gray-50'}`}>
              {label}{k && data && <span className="ml-1.5 tabular-nums">{lists[k].length}</span>}
            </button>
          ))}
        </div>
        {data?.scope.counted_only > 0 && (
          <p className="text-sm text-gray-600">{data.scope.counted_only} of {data.scope.clients} clients {demo ? 'are fictional samples, counted but not open here' : 'are counted from their last visit; open one to see its cases'}.</p>
        )}

        <div className="space-y-5">
            <section className="card self-start overflow-hidden" aria-labelledby="queue-h">
              <h2 id="queue-h" className="border-b border-gray-100 px-4 py-3 text-base font-bold text-gray-900 sm:px-5">
                {VIEWS[view ?? 'you'].title}
              </h2>
              {!data ? <p className="px-5 py-6 text-sm text-gray-600">{error ? 'Case priorities will appear when the connection recovers.' : 'Opening the case queue…'}</p>
                : lists[view ?? 'you'].length > 0 ? <Rows items={lists[view ?? 'you']} />
                  : only && every.some((x) => x.client_id !== only)
                    ? <p className="flex flex-wrap items-center gap-3 px-5 py-6 text-sm text-gray-700">No rows match this client in this view. <button type="button" className={link} onClick={() => set('c', null)}>Show all clients</button></p>
                    : <p className="px-5 py-6 text-sm text-gray-700">{VIEWS[view ?? 'you'].empty}{view === 'week' && next && ` The next one is ${day(next.date)}, ${inDays(next.days_left)}.`}</p>}
              {!only && counted(key).length > 0 && (
                <details className="border-t border-gray-100 px-5 py-3 text-sm">
                  <summary className="min-h-8 cursor-pointer font-semibold text-gray-800">
                    Counted, not open here ({counted(key).reduce((n, c) => n + c.waiting[key], 0)} {COUNTED[key]}, {counted(key).length} clients)
                  </summary>
                  <ul className="mt-2 divide-y divide-gray-100">
                    {counted(key).map((c) => (
                      <Row key={c.name} title={`${c.name} · ${cases(c.waiting[key])} ${COUNTED[key]}`}
                           sub={c.sample ? 'Fictional sample client: its cases are counted here but not open in the demo.' : 'Open this client to see its cases.'}
                           href={c.sample ? null : `#case/${c.client_id}/`} action="Open client" />
                    ))}
                  </ul>
                </details>
              )}
              {unopened.length > 0 && (
                <p className="border-t border-gray-100 px-5 py-3 text-sm text-gray-600">
                  Not opened since the server restarted, so not counted: {names(unopened.map((c) => c.name))}. Open a client to count its cases.
                </p>
              )}
            </section>
            {!view && data && ['shop', 'supplier'].map((k) => (
              <details key={k} className="card overflow-hidden">
                <summary className="min-h-12 cursor-pointer px-4 py-3 text-base font-bold text-gray-900 sm:px-5">{VIEWS[k].title} <span className="font-normal text-gray-600">({lists[k].length})</span></summary>
                {lists[k].length ? <Rows items={lists[k]} /> : <p className="border-t border-gray-100 px-5 py-4 text-sm text-gray-700">{only ? 'None for this client.' : VIEWS[k].empty}</p>}
              </details>
            ))}
          {data && (
            <section aria-labelledby="rp-h">
              <h2 id="rp-h" className="flex items-center gap-2 text-base font-bold text-gray-900"><MessageSquareText aria-hidden="true" className="h-4 w-4" />Latest replies</h2>
              {data.replies.length === 0 ? <p className="mt-2 text-sm text-gray-700">No replies yet. When a shop or supplier answers a question you approved, it shows here.</p> : (
                <ul className="card mt-2 divide-y divide-gray-100 overflow-hidden">
                  {data.replies.slice(0, 3).map((r) => (
                    <li key={`${r.case_id}:${r.at}`} className="grid gap-x-4 gap-y-1 px-4 py-3 text-sm sm:grid-cols-[minmax(0,1fr)_auto] sm:px-5">
                      <div className="min-w-0">
                        <p className="text-gray-900"><b>{r.from}</b> <span className="text-gray-600">· {r.client}{r.invoice_no && <> · <span className="font-mono">{r.invoice_no}</span></>}</span></p>
                        <p className="mt-0.5 line-clamp-2 text-gray-900 [overflow-wrap:anywhere]">{r.said}</p>
                        <p className="text-gray-600">{r.how}</p>
                      </div>
                      <a href={r.link} className="self-center text-sm font-semibold text-accent-700 underline">Open case</a>
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-3 text-sm"><a href="#deadlines" className={link}>All GSTR-3B filing dates</a></p>
            </section>
          )}
        </div>
      </main>
      {demo && <p className="no-print px-4 py-4 text-xs text-gray-500 sm:px-6">Simulated: mock GST portal and a fictional practice. Every client opens; your clicks change only your own copy.</p>}
    </div>
  );
}
