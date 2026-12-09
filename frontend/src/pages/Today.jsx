import React, { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { flushSync } from 'react-dom';
import { ArrowRight, CalendarClock, MessageSquareText, ShieldAlert, Store, Truck, UserRound } from 'lucide-react';
import { getToday } from '../api';
import StatTile from '../components/ui/StatTile';
import { istDate, istTime } from '../status';
import { routeFor, safeDecode, setHashParam, splitHash } from '../route';
import { getMe } from '../api';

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

// Each tile is a filter on the work queue: which cases it shows, and what a client counted only contributes.
const FILTERS = {
  you: { label: 'Needs you', title: 'Needs you now', key: 'you', empty: 'Nothing needs you right now. When a draft is ready to approve or a case comes back to you, it shows here.' },
  week: { label: 'Due this week', title: 'Clients with GSTR-3B due this week', key: 'you', empty: 'No GSTR-3B is due in the next 7 days.' },
  shop: { label: 'Waiting on shop', title: 'Waiting on a shop', key: 'shop', empty: 'No case waits on a shop. Questions you approve show here until the shop answers.' },
  supplier: { label: 'Waiting on supplier', title: 'Waiting on a supplier', key: 'supplier', empty: 'No case waits on a supplier.' },
};
const COUNTED = { you: 'need you', shop: 'wait on the shop', supplier: 'wait on the supplier' };

const button = 'inline-flex min-h-[2.25rem] items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600';

const TURN = { you: [UserRound, 'Needs you'], shop: [Store, 'Waiting on shop'], supplier: [Truck, 'Waiting on supplier'] };

function Row({ title, money, reason, href, action, turn, days }) {
  const [Icon, who] = TURN[turn] ?? [];
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3">
      <div className="min-w-0 flex-1 basis-60">
        {(Icon || days != null) && <p className="mb-0.5 flex items-center gap-1 text-xs font-semibold text-gray-700">{Icon && <><Icon aria-hidden="true" className="h-3.5 w-3.5" />{who} · </>}{days != null && `GSTR-3B ${inDays(days)}`}</p>}
        <p className="text-sm font-semibold text-gray-900">{title}{money && <span className="ml-2 font-normal tabular-nums text-gray-700">{money}</span>}</p>
        <p className="text-sm text-gray-600">{reason}</p>
      </div>
      {href && <a href={href} className={`${button} bg-accent-600 text-white hover:bg-accent-700`}>{action}<ArrowRight aria-hidden="true" className="h-4 w-4" /></a>}
    </li>
  );
}

// The CA's first screen each morning: what needs them now across every client.
export default function Today({ demo }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useHash();  // a Back or a link re-renders; setHashParam below re-renders through tick
  const asked = splitHash(window.location.hash).params.get('show');
  const filter = FILTERS[asked] ? asked : 'you';  // an unknown value falls back to the default
  const setFilter = (k) => { setHashParam('show', k, 'you'); setTick((n) => n + 1); };
  const [, setTick] = useState(0);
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

  const f = FILTERS[filter];
  const week = new Set(data?.due_this_week ?? []);
  const inFilter = (client) => filter !== 'week' || week.has(client);
  const items = !data ? [] : (filter === 'shop' || filter === 'supplier' ? data.waiting.filter((x) => x.waits_on === filter) : data.needs_you)
    .filter((x) => inFilter(x.client));
  const counted = (data?.counted_only ?? []).filter((c) => c.waiting?.[f.key] > 0 && inFilter(c.name));
  const unopened = (data?.counted_only ?? []).filter((c) => c.waiting === null);
  const t = data?.tiles;
  const tile = (k) => ({ pressed: filter === k, onClick: () => setFilter(k) });
  const next = data?.deadlines.find((d) => d.days_left >= 0);

  return (
    <div className="min-h-screen">
      {demo && (
        <div role="status" className="flex items-center gap-2 border-b border-amber-300 bg-amber-100 px-4 py-2 text-sm text-amber-900 sm:px-6">
          <ShieldAlert aria-hidden="true" className="h-4 w-4 shrink-0" />
          <span><b>SIMULATED:</b> mock GST portal and a fictional practice. Every client opens; your clicks change only your own copy.</span>
        </div>
      )}
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-gray-200 bg-white px-4 py-3 sm:px-6">
        <span aria-hidden="true" className="grid h-8 w-8 place-items-center rounded-lg bg-accent-600 font-display text-lg font-bold text-white">V</span>
        <h1 ref={heading} tabIndex={-1} className="font-display text-xl font-bold text-gray-900 focus:outline-none">Today</h1>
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

      <main className="space-y-5 px-4 py-5 sm:px-6" aria-busy={!data}>
        {data && (
          <div>
            <p className="font-display text-2xl font-bold text-gray-900">{data.openable} decision{data.openable === 1 ? '' : 's'} you can open</p>
            <p className="text-sm text-gray-600">
              {t.needs_you} need you across {data.scope.clients} client{data.scope.clients === 1 ? '' : 's'}.
              {data.scope.counted_only > 0 && ` ${data.scope.counted_only} of those clients ${demo ? 'are fictional samples, counted but not open here' : 'are counted from their last visit; open one to see its cases'}.`}
            </p>
          </div>
        )}
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <StatTile value={t?.needs_you ?? '–'} label="Needs you" tone="warning" strong {...tile('you')} />
          <StatTile value={t?.due_this_week ?? '–'} label="Due this week" tone="danger" {...tile('week')} />
          <StatTile value={t?.waiting_shop ?? '–'} label="Waiting on shop" tone="accent" {...tile('shop')} />
          <StatTile value={t?.waiting_supplier ?? '–'} label="Waiting on supplier" tone="neutral" {...tile('supplier')} />
        </div>

        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <section className="card self-start overflow-hidden" aria-labelledby="queue-h">
            <h2 id="queue-h" className="border-b border-gray-100 px-5 py-3 text-base font-bold text-gray-900">
              {f.title} <span className="font-normal text-gray-600">({items.length})</span>
            </h2>
            {!data ? <p role="status" className="px-5 py-6 text-sm text-gray-600">Loading every client's cases… The first visit takes a few seconds while each client's month is set up.</p>
              : items.length === 0
                ? <p className="px-5 py-6 text-sm text-gray-700">{f.empty}{filter === 'week' && next && ` The next one is ${day(next.date)}, ${inDays(next.days_left)}.`}</p>
                : <ul className="stagger divide-y divide-gray-100">
                    {items.map((x) => (
                      <Row key={`${x.client_id}:${x.case_id}`} href={x.link} action="Open case"
                           title={`${x.client} · ${x.supplier ?? ''}${x.invoice_no ? ` ${x.invoice_no}` : ''}`}
                           money={x.amount_text && `${x.amount_text} ${x.amount_label}`} reason={x.reason} turn={filter === x.waits_on ? null : x.waits_on /* the list heading already says who */} days={x.days_left} />
                    ))}
                  </ul>}
            {counted.length > 0 && (
              <details className="border-t border-gray-100 px-5 py-3 text-sm">
                <summary className="min-h-8 cursor-pointer font-semibold text-gray-800">
                  Counted, not open here ({counted.reduce((n, c) => n + c.waiting[f.key], 0)} {COUNTED[f.key]}, {counted.length} clients)
                </summary>
                <ul className="mt-2 divide-y divide-gray-100">
                  {counted.map((c) => (
                    <Row key={c.name} title={`${c.name} · ${cases(c.waiting[f.key])} ${COUNTED[f.key]}`}
                         reason={c.sample ? 'Fictional sample client: its cases are counted here but not open in the demo.' : 'Open this client to see its cases.'}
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

          <div className="space-y-5">
            <section className="card p-5" aria-labelledby="dl-h">
              <h2 id="dl-h" className="flex items-center gap-2 text-base font-bold text-gray-900"><CalendarClock aria-hidden="true" className="h-4 w-4" />GSTR-3B dates</h2>
              <p className="mt-0.5 text-xs text-gray-600">From the filing calendar rule card, for each client’s scheme and state.</p>
              {data && data.deadlines.length === 0 && <p className="mt-3 text-sm text-gray-700">No dates yet: add a client to see its GSTR-3B dates.</p>}
              <ul className="mt-3 space-y-3">
                {data?.deadlines.map((d) => (
                  <li key={d.date} className="text-sm">
                    <p className="font-semibold text-gray-900">{day(d.date)} <span className={d.days_left < 0 ? 'text-red-700' : d.days_left <= 7 ? 'text-amber-800' : 'text-gray-600'}>· {inDays(d.days_left)}</span></p>
                    {Object.keys(d.links ?? {}).length > 0 ? (
                      <p className="text-gray-700">Return pack for {d.clients.map((n, i) => <React.Fragment key={n}>{i > 0 && ', '}
                        {d.links[n] ? <a href={d.links[n]} className="font-semibold text-accent-700 underline">{n}</a> : n}</React.Fragment>)}
                        <span className="text-gray-600"> (you file on the portal)</span></p>
                    ) : <p className="text-gray-600">{d.clients.length} client{d.clients.length === 1 ? '' : 's'}: {names(d.clients)}</p>}
                  </li>
                ))}
              </ul>
            </section>

            <section className="card p-5" aria-labelledby="rp-h">
              <h2 id="rp-h" className="flex items-center gap-2 text-base font-bold text-gray-900"><MessageSquareText aria-hidden="true" className="h-4 w-4" />Latest replies</h2>
              {data && data.replies.length === 0 && <p className="mt-3 text-sm text-gray-700">No replies yet. Approve a question in <b>Needs you</b>; when the shop or supplier answers, it shows here with how it was read.</p>}
              <ul className="mt-3 space-y-4">
                {data?.replies.slice(0, 3).map((r) => (
                  <li key={`${r.case_id}:${r.at}`} className="text-sm">
                    <p className="text-gray-900"><b>{r.from}</b> <span className="text-gray-600">· {r.client} · {istDate(r.at)} {istTime(r.at).slice(0, 5)}</span></p>
                    <blockquote className="mt-1 border-l-2 border-gray-300 pl-2 text-gray-800">{r.said}</blockquote>
                    <p className="mt-1 text-gray-600">{r.how}. <a href={r.link} className="font-semibold text-accent-700 underline">Open case</a></p>
                  </li>
                ))}
              </ul>
              {data?.replies.length > 3 && (
                <details className="mt-3 text-sm"><summary className="min-h-8 cursor-pointer font-semibold text-gray-800">All replies ({data.replies.length})</summary>
                  <ul className="mt-2 space-y-3">
                    {data.replies.slice(3).map((r) => (
                      <li key={`${r.case_id}:${r.at}`}><b>{r.from}</b> <span className="text-gray-600">· {r.client}</span>: {r.said} <a href={r.link} className="font-semibold text-accent-700 underline">Open case</a></li>
                    ))}
                  </ul></details>
              )}
            </section>
          </div>
        </div>
      </main>
    </div>
  );
}
