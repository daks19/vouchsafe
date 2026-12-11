import React, { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { flushSync } from 'react-dom';
import { CalendarClock, MessageSquareText } from 'lucide-react';
import { getToday } from '../../api';
import { istDate, istTime } from '../../status';
import { routeFor, safeDecode, setHashParam, splitHash } from '../../route';
import { getMe } from '../../api';
import Headline from '../../components/ui/Headline';
import DeadlineStrip from '../../components/pictures/DeadlineStrip';
import { stripPoints } from '../../components/pictures/model';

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
  // A new page slides in. Opening a case doesn't move the page: its panel slides once the case has loaded (App).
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
// `lead`: the one row to start with. It alone gets the filled button, so it stands out from the rest.
function Row({ title, sub, amount, label, href, action, lead }) {
  return (
    <li className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 px-4 py-3 sm:grid-cols-[minmax(0,1fr)_7rem_12.5rem] sm:px-5">
      <div className="min-w-0">
        <p className="text-sm font-semibold text-gray-900">{title}</p>
        <p className="text-sm text-gray-600">{sub}</p>
      </div>
      <p className="text-right">{amount && <><span className="block font-display text-lg font-bold leading-tight tabular-nums text-gray-900">{amount}</span><span className="block text-xs text-gray-600">{label}</span></>}</p>
      {href && <a href={href} className={`${button} col-span-2 sm:col-span-1 ${lead ? 'bg-accent-800 text-white hover:bg-accent-900' : 'border border-gray-300 bg-white text-gray-800 hover:bg-gray-50'}`}>{action}</a>}
    </li>
  );
}

const CaseRow = ({ x, lead }) => (
  <Row href={x.link} action={x.action} lead={lead}
       title={x.invoice_no ? <><span className="font-mono text-accent-700">{x.invoice_no}</span>{x.supplier && ` · ${x.supplier}`}</> : x.supplier}
       sub={`${x.client}. ${happened(x.reason)}`} amount={x.amount_text} label={x.amount_label} />
);

// items arrive most urgent first; rows that share a due date sit under one heading
const byDue = (items) => items.reduce((groups, x) => {
  const last = groups.at(-1);
  if (last && last.days === x.days_left) last.rows.push(x); else groups.push({ days: x.days_left, rows: [x] });
  return groups;
}, []);

function Rows({ items, lead = false }) {
  return byDue(items).map((g, gi) => (
    <React.Fragment key={g.days ?? 'none'}>
      {g.days != null && <h3 className={`border-y border-gray-200 bg-gray-100 px-4 py-1.5 text-xs font-bold uppercase tracking-wide sm:px-5 ${g.days <= 7 ? 'text-[var(--stamp)]' : 'text-gray-700'}`}>GSTR-3B due {g.days === 1 ? 'tomorrow' : inDays(g.days)} · {cases(g.rows.length)}</h3>}
      <ul className="stagger divide-y divide-gray-100">{g.rows.map((x, i) => <CaseRow key={`${x.client_id}:${x.case_id}`} x={x} lead={lead && gi === 0 && i === 0} />)}</ul>
    </React.Fragment>
  ));
}

// One GSTR-3B date and the clients it is due for, each linking to its return pack.
function Due({ d }) {
  return (
    <li className="text-sm">
      <p className="font-semibold text-gray-900">{day(d.date)} <span className={d.days_left < 0 ? 'text-red-700' : d.days_left <= 7 ? 'text-amber-800' : 'text-gray-600'}>· {inDays(d.days_left)}</span></p>
      {Object.keys(d.links ?? {}).length > 0 ? (
        <p className="text-gray-700">Return pack for {d.clients.map((n, i) => <React.Fragment key={n}>{i > 0 && ', '}
          {d.links[n] ? <a href={d.links[n]} className="font-semibold text-accent-700 underline">{n}</a> : n}</React.Fragment>)}
          <span className="text-gray-600"> (you file on the portal)</span></p>
      ) : <p className="text-gray-600">{d.clients.length} client{d.clients.length === 1 ? '' : 's'}: {names(d.clients)}</p>}
    </li>
  );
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
  const [welcome, setWelcome] = useState(null);  // "Signed in as …", shown once after sign-in
  useEffect(() => {
    if (!sessionStorage.getItem('vs-welcome')) return;
    sessionStorage.removeItem('vs-welcome');
    getMe().then((u) => setWelcome(u?.name || u?.email || null)).catch(() => {});
  }, []);
  const heading = useRef(null);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, []);
  useEffect(() => {
    const load = () => getToday().then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message));
    load();
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, []);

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
  const link = 'font-semibold text-accent-700 underline';

  return (
    <div className="min-h-screen">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-gray-200 bg-white px-4 py-3 sm:px-6">
        <h1 ref={heading} tabIndex={-1} className="text-[1.75rem] font-bold leading-tight tracking-tight text-gray-900 focus:outline-none">Today</h1>
        {data && <p className="text-sm text-gray-600">
          {day(data.today)}{demo && ' (demo date)'} · as of {istTime(data.as_of)} IST
        </p>}
        <a href={demo ? '#cases' : '#'} className={`${button} ml-auto border border-gray-300 bg-white text-gray-700 hover:bg-gray-50`}>Client workspace</a>
      </header>
      {error && <p role="alert" className="bg-red-50 px-6 py-2 text-sm text-red-700">{error}</p>}
      {welcome && (
        <p role="status" className="flex items-center gap-3 border-b border-emerald-200 bg-emerald-50 px-6 py-2 text-sm text-emerald-900">
          <span>Signed in as {welcome}.{data && ` ${data.openable} decision${data.openable === 1 ? '' : 's'} you can open.`}</span>
          <button type="button" onClick={() => setWelcome(null)} className="ml-auto min-h-8 font-semibold underline">Close</button>
        </p>
      )}

      <main className="space-y-4 px-4 py-5 sm:px-6" aria-busy={!data}>
        {data && (() => {
          const by = new Set(lists.you.map((x) => x.client)).size;
          const d = only ? due : next;
          const when = d && (d.days_left === 0 ? 'today' : d.days_left === 1 ? 'tomorrow' : `in ${d.days_left} days`);
          const lead = `${lists.you.length ? `${lists.you.length} decision${lists.you.length === 1 ? '' : 's'} wait${lists.you.length === 1 ? 's' : ''} for you${only ? '' : ` across ${by} client${by === 1 ? '' : 's'}`}.` : 'Nothing waits for your decision.'}${
            d ? ` GSTR-3B is due ${when}${only ? '' : ` for ${d.clients.length} client${d.clients.length === 1 ? '' : 's'}`}.` : ''}`;
          return (
            // the counts per person are on the buttons below, once
            <Headline eyebrow={only ? `${chosen?.client ?? 'This client'} · open cases` : `Your practice · ${data.scope.clients} clients`} lead={lead} />
          );
        })()}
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
        <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0" role="group" aria-labelledby="show-h">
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

        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="space-y-4">
            <section className="card self-start overflow-hidden" aria-labelledby="queue-h">
              <h2 id="queue-h" className="border-b border-gray-100 px-4 py-3 text-base font-bold text-gray-900 sm:px-5">
                {VIEWS[view ?? 'you'].title}
              </h2>
              {!data ? <p role="status" className="px-5 py-6 text-sm text-gray-600">Loading every client's cases… The first visit takes a few seconds while each client's month is set up.</p>
                : lists[view ?? 'you'].length > 0 ? <Rows items={lists[view ?? 'you']} lead={key === 'you'} />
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
          </div>

          <div className="space-y-5">
            <section className="card p-5" aria-labelledby="dl-h">
              <h2 id="dl-h" className="flex items-center gap-2 text-base font-bold text-gray-900"><CalendarClock aria-hidden="true" className="h-4 w-4" />GSTR-3B dates</h2>
              <p className="mt-0.5 text-xs text-gray-600">From the filing calendar rule card, for each client’s scheme and state.</p>
              {data && data.deadlines.length === 0 && <p className="mt-3 text-sm text-gray-700">No dates yet: add a client to see its GSTR-3B dates.</p>}
              {data?.deadlines.length > 0 && <DeadlineStrip compact points={stripPoints(data.deadlines.map((d) => ({
                date: d.date, days_left: d.days_left, label: `GSTR-3B · ${d.clients.length} client${d.clients.length === 1 ? '' : 's'}` })))} />}
              <ul className="mt-3 space-y-3">
                {data?.deadlines.slice(0, 1).map((d) => <Due key={d.date} d={d} />)}
              </ul>
              {data?.deadlines.length > 1 && (
                <details className="mt-2 text-sm"><summary className="min-h-8 cursor-pointer font-semibold text-gray-800">Later dates ({data.deadlines.length - 1})</summary>
                  <ul className="mt-2 space-y-3">{data.deadlines.slice(1).map((d) => <Due key={d.date} d={d} />)}</ul></details>
              )}
            </section>

            <section className="card p-5" aria-labelledby="rp-h">
              <h2 id="rp-h" className="flex items-center gap-2 text-base font-bold text-gray-900"><MessageSquareText aria-hidden="true" className="h-4 w-4" />Latest replies</h2>
              {data && data.replies.length === 0 && <p className="mt-3 text-sm text-gray-700">No replies yet. Approve a question under <b>Needs your decision</b>; when the shop or supplier answers, it shows here with how it was read.</p>}
              <ul className="mt-3 space-y-4">
                {data?.replies.slice(0, 3).map((r) => (
                  <li key={`${r.case_id}:${r.at}`} className="text-sm">
                    <p className="text-gray-900"><b>{r.from}</b> <span className="text-gray-600">· {r.client} · {istDate(r.at)} {istTime(r.at).slice(0, 5)}</span></p>
                    {/* the bill it answers, so two shops giving the same answer don't read as one reply twice */}
                    {(r.invoice_no || r.supplier) && <p className="text-gray-700">About {r.invoice_no && <span className="font-mono text-accent-700">{r.invoice_no}</span>}{r.invoice_no && r.supplier && ' · '}{r.supplier}</p>}
                    <blockquote className="mt-1 rounded-lg rounded-tl-sm bg-gray-100 px-3 py-2 text-gray-900 [overflow-wrap:anywhere]">{r.said}</blockquote>
                    <p className="mt-1 text-gray-600">{r.how}. <a href={r.link} className="font-semibold text-accent-700 underline">Open case</a></p>
                  </li>
                ))}
              </ul>
              {data?.replies.length > 3 && (
                <details className="mt-3 text-sm"><summary className="min-h-8 cursor-pointer font-semibold text-gray-800">All replies ({data.replies.length})</summary>
                  <ul className="mt-2 space-y-3">
                    {data.replies.slice(3).map((r) => (
                      <li key={`${r.case_id}:${r.at}`}><b>{r.from}</b> <span className="text-gray-600">· {r.client}{r.invoice_no && ` · ${r.invoice_no}`}</span>: {r.said} <a href={r.link} className="font-semibold text-accent-700 underline">Open case</a></li>
                    ))}
                  </ul></details>
              )}
            </section>
          </div>
        </div>
      </main>
      {demo && <p className="no-print px-4 py-4 text-xs text-gray-500 sm:px-6">Simulated: mock GST portal and a fictional practice. Every client opens; your clicks change only your own copy.</p>}
    </div>
  );
}
