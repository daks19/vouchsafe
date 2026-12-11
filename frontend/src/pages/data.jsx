// The data pages: each is a list or a rule form over what the server computes.
import React, { useCallback, useEffect, useState } from 'react';
import { call, caseHref, clientOnScreen, getMode, getPortfolio, getReadback, post, route, uploadBill } from '../api';
import { Check, Clock, Minus, Scale, Store, Truck } from 'lucide-react';
import BillUpload from '../components/BillUpload';
import People from '../components/People';
import Team from '../components/Team';
import DataTable from '../components/table/DataTable';
import SidePanel from '../components/SidePanel';
import RuleForm from '../components/RuleForm';
import { historyLine } from '../components/caseWords';
import { useHash } from './Today';
import { safeDecode, setHashParam, splitHash } from '../route';
import BarChart from '../components/ui/BarChart';
import PageHeader from '../components/ui/PageHeader';
import StatTile from '../components/ui/StatTile';
import Badge from '../components/ui/Badge';
import { istDate, istTime, htmlLang, STATUS, WORKFLOW } from '../status';

const inr = (digits) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: digits, maximumFractionDigits: 2 });
const INR0 = inr(0), INR2 = inr(2);
const money = (v) => (v == null ? '' : (/\.\d*[1-9]/.test(String(v)) ? INR2 : INR0).format(v));  // ₹41,439.50, ₹8,100
const dmy = (iso) => iso?.split('-').reverse().join('-') ?? '';
const when = (iso) => `${istDate(iso)} ${istTime(iso).slice(0, 5)}`;
const btn = 'min-h-8 rounded-lg border border-gray-400 bg-white px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50 disabled:opacity-50';
const col = (key, label, value = (r) => r[key], more = {}) => ({ key, label, value, ...more });
const amount = (key, label, value = (r) => r[key]) => col(key, label, value, { right: true, render: (r) => money(value(r)) });
const date = (key, label) => col(key, label, undefined, { render: (r) => <span className="whitespace-nowrap">{dmy(r[key])}</span> });
const caseLink = (r) => r.case_id && <a className="font-semibold text-accent-700 underline" href={caseHref(r.case_id)}>Open case</a>;

function useData(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const load = useCallback(() => (path ? call(path) : Promise.resolve(null)).then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message)), [path]);
  useEffect(() => { load(); }, [load]);
  return { data, error, setData, setError, load, loading: !data && !error };
}

// Two or three equal choices read as one segmented control; more become separate chips.
function Chips({ options, value, onPick }) {
  const few = options.length <= 3;
  const look = (on) => (few ? `rounded-lg px-4 ${on ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-700'}`
    : `rounded-full border px-3 ${on ? 'border-accent-600 bg-accent-600 text-white' : 'border-gray-400 bg-white text-gray-800'}`);
  return (
    <div className={`no-print flex flex-wrap ${few ? 'w-fit gap-1 rounded-xl bg-gray-500/15 p-1' : 'gap-2'}`} role="group" aria-label="Show">
      {options.map(([k, label, count, title]) => (
        <button key={k} type="button" aria-pressed={value === k} onClick={() => onPick(k)} title={title} className={`min-h-9 text-sm font-semibold ${look(value === k)}`}>
          {label} <span className="tabular-nums">{count}</span>
        </button>
      ))}
    </div>
  );
}

function Page({ title, sub, error, retry, actions, children }) {
  return (
    <main className="animate-fade-in-up space-y-4 p-4 sm:p-6">
      <PageHeader title={title} sub={sub}>{actions}</PageHeader>
      {error && (
        <p role="alert" className="flex flex-wrap items-center gap-3 rounded-lg bg-red-50 p-3 text-sm text-red-800">
          <span>{error}</span>
          {retry && <button type="button" onClick={retry} className="min-h-8 rounded-lg border border-red-300 bg-white px-3 font-semibold text-red-900">Try again</button>}
        </p>
      )}
      {children}
    </main>
  );
}

const PRIORITY = {
  overdue: ['GSTR-3B past due, cases need you', 'fill-red-600'], this_week: ['Due within 7 days, cases need you', 'fill-amber-500'],
  needs_you: ['Cases need you', 'fill-amber-300'], waiting: ['Waiting on the shop or suppliers', 'fill-accent-400'],
  clear: ['Nothing open', 'fill-emerald-500'], unopened: ['Not opened yet', 'fill-gray-300'],
};

// A priority board: tiles, open cases per type, clients per priority (a bar filters the list). Every count is the server's.
export function Portfolio({ demo }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useHash();  // Back re-renders; picking a bar rewrites the address (setHashParam) and bumps tick
  const [, setTick] = useState(0);
  const asked = splitHash(window.location.hash).params.get('priority');
  const pick = PRIORITY[asked] || asked === 'need_you' ? asked : null;  // an unknown value shows every client
  const setPick = (k) => { setHashParam('priority', k ?? '', ''); setTick((n) => n + 1); };
  const load = () => getPortfolio().then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  const w = (k, label) => col(k, label, (r) => r.waiting?.[k], { right: true });
  const t = data?.tiles;
  const rows = (data?.clients ?? []).filter((r) => !pick || (pick === 'need_you' ? r.waiting?.you > 0 : r.priority === pick));
  const showing = pick === 'need_you' ? 'Clients needing you' : PRIORITY[pick]?.[0];
  const opens = (k) => ({ pressed: pick === k, onClick: () => setPick(pick === k ? null : k) });
  return (
    <Page title="Portfolio" sub={`Every client, who its cases wait on, and the GSTR-3B date.${demo ? ' Fictional clients.' : ''}`} error={error} retry={load}>
      {t && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <StatTile value={t.clients} label="Clients" pressed={!pick} onClick={() => setPick(null)} />
          <StatTile value={t.need_you} label="Clients needing you" tone={t.need_you ? 'warning' : 'success'} {...opens('need_you')} />
          <StatTile value={t.overdue} label="GSTR-3B past due, cases open" tone={t.overdue ? 'danger' : 'success'} {...opens('overdue')} />
          <StatTile value={t.open_cases} label="Open cases" tone="accent" />
        </div>
      )}
      {t?.not_opened > 0 && <p className="text-sm text-gray-700">{t.not_opened} client{t.not_opened === 1 ? '' : 's'} not opened since the server started: open one to count its cases.</p>}
      {pick && <p className="text-sm text-gray-800">Showing: {showing}. <button type="button" className="font-semibold text-accent-700 underline" onClick={() => setPick(null)}>Show all clients</button></p>}
      <DataTable name="portfolio" loading={!data && !error} rows={rows}
                 empty={pick ? <>No client matches this filter. <button type="button" className="font-semibold text-accent-700 underline" onClick={() => setPick(null)}>Show all clients</button></> : 'No clients yet.'} columns={[col('name', 'Client', undefined, { render: (r) => (r.link
          ? <a href={r.link} className="font-semibold text-accent-700 underline">{r.name}</a>
          : <span>{r.name}{r.sample && <span className="block text-xs font-normal text-gray-600">Sample, counted only</span>}</span>) }),
        col('why', 'Why'),
        w('you', 'On you'), w('shop', 'On the shop'), w('supplier', 'On suppliers'), date('gstr3b_due', 'GSTR-3B due'), col('days_left', 'Days left', undefined, { right: true })]} />
      {data && (
        <div className="grid gap-3 lg:grid-cols-2">
          <BarChart title="Clients by priority" sub="Pick a bar to list those clients." group="Priority" unit="clients"
                    rows={data.by_priority.map((b) => ({ key: b.key, label: PRIORITY[b.key][0], value: b.count, fill: PRIORITY[b.key][1] }))}
                    picked={pick} onPick={setPick} />
          <BarChart title="Open cases by type, all clients" sub="Cases not yet resolved or declined." group="Case type" unit="cases"
                    rows={data.by_type.map((b) => ({ key: b.key, label: WORKFLOW[b.key].label, value: b.count }))} />
        </div>
      )}
    </Page>
  );
}

const TABS = [['all', 'All'], ['matched', 'Matched'], ['partly', 'Partly matched'], ['amount_mismatch', 'Mismatch'], ['missing_in_2b', 'Missing in 2B'], ['missing_in_books', 'Missing in books'], ['duplicate_in_books', 'Entered twice']];

const TONE = { matched: 'bg-emerald-50 text-emerald-800', partly: 'bg-emerald-50 text-emerald-800', amount_mismatch: 'bg-amber-50 text-amber-900',
  missing_in_2b: 'bg-red-50 text-red-800', missing_in_books: 'bg-red-50 text-red-800', duplicate_in_books: 'bg-amber-50 text-amber-900' };

// Books, GSTR-2B and the difference per status; a status opens its invoices below.
function Summary({ lines, tab, setTab }) {
  const names = Object.fromEntries(TABS);
  const th = 'px-2 py-1 font-semibold';
  const cells = (d) => (<><td className="whitespace-nowrap px-2 py-1 text-right tabular-nums">{d.count}</td>
    <td className="whitespace-nowrap px-2 py-1 text-right tabular-nums">{money(d.taxable)}</td><td className="whitespace-nowrap px-2 py-1 text-right tabular-nums">{money(d.tax)}</td></>);
  return (
    <section className="card overflow-x-auto p-0" aria-labelledby="summary">
      <h2 id="summary" className="px-4 pt-3 font-bold text-gray-900">Summary</h2>
      <p className="px-4 text-xs text-gray-600">Difference = books minus GSTR-2B. Pick a status to see its invoices.</p>
      <table className="mt-2 w-full text-sm">
        <thead className="text-xs text-gray-700">
          <tr className="border-b border-gray-200"><th className={`${th} text-left`} rowSpan={2}>Status</th>
            <th className={th} colSpan={3}>Books</th><th className={th} colSpan={3}>GSTR-2B</th><th className={th} colSpan={3}>Difference</th></tr>
          <tr className="border-b border-gray-200">{['books', 'gstr2b', 'diff'].map((g) => ['Bills', 'Taxable', 'GST'].map((h) =>
            <th key={g + h} className={`${th} text-right`}>{h}</th>))}</tr>
        </thead>
        <tbody>
          {lines.map((l) => l.status === 'total' ? (
            <tr key="total" className="border-t-2 border-gray-300 font-bold"><td className="px-2 py-1">Total</td>{cells(l.books)}{cells(l.gstr2b)}{cells(l.diff)}</tr>
          ) : (
            <tr key={l.status} className={`border-t border-gray-100 ${TONE[l.status] ?? ''}`}>
              <td className="px-2 py-1"><button type="button" aria-pressed={tab === l.status} onClick={() => setTab(l.status)}
                className="text-left font-semibold underline">{names[l.status] ?? l.status}</button></td>
              {cells(l.books)}{cells(l.gstr2b)}{cells(l.diff)}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

const signed = (s) => (/^-?0(\.0+)?$/.test(s) ? '₹0' : s.startsWith('-') ? `−${money(s.slice(1))}` : `+${money(s)}`);

// One invoice, books beside GSTR-2B, with the server's difference carrying its sign.
function Compare({ r }) {
  const num = 'px-3 py-1 text-right tabular-nums';
  const line = (label, f, show, diff) => (
    <tr className="border-t border-accent-200"><th scope="row" className="py-1 pr-3 text-left font-normal text-gray-700">{label}</th>
      {[r.books, r.gstr2b].map((x, i) => <td key={i} className={`${num} ${r.differs.includes(f) ? 'font-semibold text-amber-900' : ''}`}>{x ? show(x[f]) : 'Not there'}</td>)}
      <td className={`${num} font-semibold`}>{diff ? signed(r.diff[f]) : r.differs.includes(f) ? 'Differs' : ''}</td></tr>
  );
  return (
    <div className="max-w-2xl space-y-2">
      <table className="w-full text-sm">
        <thead className="text-xs text-gray-700"><tr><td /><th scope="col" className={num}>Books</th><th scope="col" className={num}>GSTR-2B</th><th scope="col" className={num}>Books minus 2B</th></tr></thead>
        <tbody>{line('Invoice', 'invoice_no', (v) => v)}{line('Date', 'date', dmy)}{line('Taxable', 'taxable', money, true)}{line('GST', 'tax', money, true)}</tbody>
      </table>
      {/* a wide table already shows why in its own column; a narrow one scrolls it off the screen */}
      <p className={`text-sm text-gray-900 ${r.status === 'duplicate_in_books' ? '' : 'min-[1200px]:hidden'}`}>{r.reason}{r.status === 'duplicate_in_books' && ' The copy is never claimed.'} {caseLink(r)}</p>
    </div>
  );
}

export function Reconcile() {
  const { data, error, loading, load } = useData('/api/reconcile');
  useHash();  // Back re-renders; a bar or a tab rewrites ?status= (setHashParam) and bumps tick
  const [, setTick] = useState(0);
  const params = splitHash(window.location.hash).params;
  const asked = params.get('status');
  const rows = data?.rows ?? [];
  const problem = (r) => !['matched', 'partly'].includes(r.status);
  const problems = rows.filter(problem);
  // a link to one row shows everything, so the row is there; so does a month with nothing wrong
  const usual = params.get('row') || (data && !problems.length) ? 'all' : 'attention';
  const tab = asked === 'attention' || TABS.some(([k]) => k === asked) ? asked : usual;
  const setTab = (k) => { setHashParam('status', k, usual); setTick((n) => n + 1); };
  const side = (k, f, label, show) => col(`${k}.${f}`, label, (r) => r[k]?.[f], { render: (r) => (
    <span className={r.differs.includes(f) ? 'rounded bg-amber-100 px-1 font-semibold text-amber-900' : ''}>
      {r[k] ? <span className="whitespace-nowrap">{show(r[k][f])}</span> : '–'}{r.differs.includes(f) && <span className="sr-only"> (differs)</span>}
    </span>) });
  return (
    <Page title="Reconciliation" sub="The shop's purchase register beside GSTR-2B. Only what differs is highlighted." error={error} retry={load}>
      {data?.summary && <Summary lines={data.summary} tab={tab} setTab={setTab} />}
      <Chips value={tab} onPick={setTab} options={[['attention', 'Needs attention', problems.length], ...TABS.map(([k, label]) => [k, label,
        k === 'all' ? rows.length : rows.filter((r) => r.status === k).length, k === 'partly' ? 'Matched, but the invoice number or date is written differently' : undefined])]} />
      <DataTable name="reconciliation" loading={loading} rowKey={(r) => (r.books ?? r.gstr2b).invoice_no} detail={(r) => <Compare r={r} />}
                 empty={rows.length ? <>No invoices with this result. <button type="button" className="font-semibold text-accent-700 underline" onClick={() => setTab('all')}>Show all {rows.length}</button></> : 'No purchase records for this period yet.'} rows={tab === 'all' ? rows : tab === 'attention' ? problems : rows.filter((r) => r.status === tab)} columns={[
        col('supplier', 'Supplier'),
        side('books', 'invoice_no', 'Books: invoice', (v) => v), side('books', 'date', 'Books: date', dmy), side('books', 'tax', 'Books: GST', money),
        side('gstr2b', 'invoice_no', '2B: invoice', (v) => v), side('gstr2b', 'date', '2B: date', dmy), side('gstr2b', 'tax', '2B: GST', money),
        col('at_risk', 'Held back', (r) => (/^0(\.0+)?$/.test(r.at_risk) ? null : r.at_risk), { right: true, render: (r) => (/^0(\.0+)?$/.test(r.at_risk) ? '' : money(r.at_risk)) }),
        col('reason', 'Why', undefined, { render: (r) => <span>{r.reason}{r.status === 'duplicate_in_books' && ' The copy is never claimed.'} {caseLink(r)}</span> })]} />
    </Page>
  );
}

const WHO_DID = { owner: 'Owner', CA: 'CA', ca: 'CA', ims: 'CA', shop: 'Shop', bill: 'Shop', supplier: 'Supplier' };
// a question sent and a hand-over are Vouchsafe's own steps, whoever they are addressed to
const whoOf = (r) => (['shop.asked', 'supplier.messaged', 'ca.handoff'].includes(r.kind) ? 'Vouchsafe' : WHO_DID[r.kind.split('.')[0]] ?? 'Vouchsafe');
const invoiceOf = (r) => (r.case_id?.includes('|') ? r.case_id.split('|')[1] : /\b[A-Z]{2,4}\/\d+\b/.exec(r.summary)?.[0] ?? '');

const IMS = { NO_ACTION: 'No action', ACCEPTED: 'Accept', REJECTED: 'Reject', PENDING: 'Pending' };

export function Ims() {
  const { data, error, loading, setData, setError, load } = useData('/api/ims');
  const [open, setOpen] = useState(null);
  const [reason, setReason] = useState('');
  const [all, setAll] = useState(false);
  const rows = data?.rows ?? [];
  const flagged = rows.filter((r) => r.case_id || r.chosen || Number(r.reversal));
  const everything = all || !flagged.length;
  const ready = (data?.rows ?? []).filter((r) => r.queue === 'ready' || r.queue === 'failed').length;
  const send = async (path, body) => {
    try { setData(await post(path, body)); setError(null); setOpen(null); } catch (e) { setError(e.message); }
  };
  return (
    <Page title="IMS board" sub="Choose per invoice, then push. Pushing is SIMULATED: nothing reaches the real GST portal." error={!open && error} retry={load}
          actions={<button type="button" disabled={!ready} className="min-h-10 rounded-lg bg-accent-600 px-4 text-sm font-semibold text-white disabled:opacity-50" onClick={() => send('/api/ims/push')}>Push {ready} (simulated)</button>}>
      {flagged.length > 0 && <Chips value={all ? 'all' : 'look'} onPick={(k) => setAll(k === 'all')} options={[['look', 'Needs a look', flagged.length, 'Has an open case, a choice waiting to be pushed, or credit to reduce'], ['all', 'All', rows.length]]} />}
      <DataTable name="ims" loading={loading} rows={everything ? rows : flagged} empty="No invoices in IMS for this period." openLabel="Decide" onOpen={(r) => { setOpen(r); setReason(r.reason ?? ''); setError(null); }} columns={[
        col('trdnm', 'Supplier'), col('inum', 'Invoice'), col('doc_type', 'Type'), date('date', 'Date'), amount('tax', 'GST'),
        amount('reversal', 'ITC to reduce'), col('action', 'On the portal', (r) => IMS[r.action]),
        col('chosen', 'Your choice', (r) => (r.chosen ? `${IMS[r.chosen]} (${r.queue})${r.error ? ` ${r.error}` : ''}` : ''))]} />
      {open && (
        <SidePanel title={`${open.trdnm} ${open.inum}`} onClose={() => setOpen(null)}>
          <p className="text-sm text-gray-700">GST {money(open.tax)} · now: {IMS[open.action]}</p>
          {open.case_id && (
            <dl className="mt-2 space-y-1 rounded-lg bg-gray-50 p-3 text-sm text-gray-800">
              <div><dt className="inline font-semibold">Latest reply: </dt><dd className="inline">{open.last_reply ? `“${open.last_reply}”` : 'none yet'}</dd></div>
              {open.recommendation && <div><dt className="inline font-semibold">Advice: </dt><dd className="inline">{open.recommendation}</dd></div>}
              <a className="font-semibold text-accent-700 underline" href={caseHref(open.case_id)}>Open the case</a>
            </dl>
          )}
          <label className="mt-3 block text-sm font-semibold text-gray-800">Reason (needed for Reject and Pending)
            <input className="form-input-base mt-1 w-full" value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            {Object.entries(IMS).map(([k, label]) => <button key={k} type="button" className={btn} onClick={() => send('/api/ims', { key: open.key, action: k, reason })}>{label}</button>)}
          </div>
        </SidePanel>
      )}
    </Page>
  );
}

export function Suppliers() {
  const hash = useHash();
  const { path, params } = splitHash(hash);
  const open = path.match(/^supplier\/(.+)$/)?.[1];
  return open ? <Supplier key={hash} name={safeDecode(open) ?? open} age={params.get('age')} /> : <VendorChase />;
}

const supplierHref = (name, age) => `#supplier/${encodeURIComponent(name)}${age ? `?age=${age}` : ''}`;
const AGES = [['0-30', '0–30 days'], ['31-60', '31–60 days'], ['61+', '61+ days']];
// One age bucket of a supplier's credit at risk; a bucket with bills opens them on the supplier's page.
const ageCol = ([k, label]) => col(`age-${k}`, label, (r) => Number(r.by_age[k].gst), { right: true, render: (r) => {
  const b = r.by_age[k];
  return b.bills.length ? <a className="font-semibold tabular-nums text-accent-700 underline" href={supplierHref(r.supplier, k)}
    aria-label={`${money(b.gst)} on ${b.bills.length} bill${b.bills.length === 1 ? '' : 's'} ${label} old`}>{money(b.gst)}</a> : <span className="text-gray-500">–</span>; } });

function VendorChase() {
  const { data, error, loading, load } = useData('/api/suppliers');
  const [all, setAll] = useState(false);
  const rows = data?.suppliers ?? [];
  const flagged = rows.filter((r) => Number(r.problems));
  return (
    <Page title="Vendor chase list" sub="Credit at risk per supplier and every message sent. A late filing is not a sign of fraud." error={error} retry={load}>
      {flagged.length > 0 && <Chips value={all ? 'all' : 'problem'} onPick={(k) => setAll(k === 'all')} options={[['problem', 'With a problem', flagged.length], ['all', 'All suppliers', rows.length]]} />}
      <DataTable name="suppliers" loading={loading} rows={all ? rows : flagged} empty="No supplier has a problem bill this month." emptyAction={{ label: 'See Reconciliation', href: '#reconcile' }} onOpen={(r) => { window.location.hash = supplierHref(r.supplier); }} openLabel="Open" columns={[
        col('supplier', 'Supplier', undefined, { render: (r) => <a className="font-semibold text-accent-700 underline" href={supplierHref(r.supplier)}>{r.supplier}</a> }),
        col('status', 'Filing'), col('bills', 'Bills', undefined, { right: true }),
        col('problems', 'With a problem', undefined, { right: true }), amount('at_risk', 'Credit at risk'), ...AGES.map(ageCol)]} />
    </Page>
  );
}

// One supplier: their bills, how many GSTR-2B shows, their open cases with the GST at stake, every message.
function Supplier({ name, age }) {
  const { data, error, load } = useData(`/api/suppliers/${encodeURIComponent(name)}`);
  const names = Object.fromEntries(TABS);
  return (
    <Page title={name} sub="Their bills this month, what GSTR-2B shows, their cases and every message. A late filing is not a sign of fraud." error={error} retry={load}
          actions={<a className={`${btn} inline-flex items-center`} href="#suppliers">Back to vendor chase</a>}>
      {data && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <StatTile value={data.in_books} label="Bills in the books" />
            <StatTile value={`${data.in_books_and_2b} of ${data.in_books}`} label="Also in GSTR-2B" tone={data.in_books_and_2b < data.in_books ? 'warning' : 'success'} />
            <StatTile value={data.open_cases.length} label="Open cases" tone="accent" />
            <StatTile value={money(data.open_stake)} label="GST at stake, open cases" tone={Number(data.open_stake) ? 'danger' : 'success'} />
          </div>
          {data.problems.length > 0 && (
            <section aria-labelledby="sup-problems" className="space-y-2">
              <h2 id="sup-problems" className="font-bold text-gray-900">Bills with a problem</h2>
              {age && <p className="text-sm text-gray-800">Showing the bills {AGES.find(([k]) => k === age)?.[1] ?? age} old with credit at risk. <a className="font-semibold text-accent-700 underline" href={supplierHref(name)}>Show every problem bill</a></p>}
              <DataTable name="supplier-problems" rows={age ? data.problems.filter((p) => p.age === age && Number(p.held)) : data.problems} columns={[col('invoice_no', 'Invoice'),
                col('age_days', 'Days old', undefined, { right: true }),
                col('status', 'Problem', (r) => names[r.status] ?? r.status), col('book_gst', 'Book GST', (r) => r.book_gst, { right: true, render: (r) => (r.book_gst == null ? '–' : money(r.book_gst)) }),
                col('gstr2b_gst', 'GSTR-2B GST', (r) => r.gstr2b_gst, { right: true, render: (r) => (r.gstr2b_gst == null ? '–' : money(r.gstr2b_gst)) }),
                amount('held', 'Held back'), col('case_id', 'Case', (r) => r.case_id ?? '', { render: caseLink })]} />
              <p className="text-sm text-gray-700">Each bill has its own case and its own message, so each message gets one approval.
                {data.latest ? <> Latest contact: {when(data.latest.at)}, {data.latest.direction === 'reply' ? 'a reply from' : 'a message to'} {data.latest.person} in {data.latest.language}: “{data.latest.text}”</> : ' No message has been sent to this supplier yet.'}</p>
            </section>
          )}
          <section aria-labelledby="sup-cases" className="space-y-2">
            <h2 id="sup-cases" className="font-bold text-gray-900">Open cases</h2>
            {data.open_cases.length === 0 ? <p className="text-sm text-gray-700">No open case.{data.closed_cases > 0 && ` ${data.closed_cases} closed.`}</p> : (
              <ul className="grid gap-2 sm:grid-cols-2">
                {data.open_cases.map((c) => (
                  <li key={c.case_id} className="card p-3 text-sm">
                    <p className="font-semibold text-gray-900">{WORKFLOW[c.workflow]?.label ?? c.workflow}</p>
                    <p className="text-gray-700">{STATUS[c.status]?.label ?? c.status}{c.stake && <> · {c.stake_label} <strong className="tabular-nums">{money(c.stake)}</strong></>}</p>
                    <a className="font-semibold text-accent-700 underline" href={caseHref(c.case_id)}>Open case</a>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section aria-labelledby="sup-bills" className="space-y-2">
            <h2 id="sup-bills" className="font-bold text-gray-900">Bills</h2>
            <DataTable name={`supplier-bills`} rows={data.bills} columns={[col('invoice_no', 'Invoice'), date('date', 'Date'), amount('tax', 'GST'),
              col('where', 'Where', (r) => (r.in_books && r.in_gstr2b ? 'Books and GSTR-2B' : r.in_books ? 'Books only' : 'GSTR-2B only')),
              col('status', 'Result', (r) => names[r.status] ?? r.status), col('case_id', 'Case', (r) => r.case_id ?? '', { render: caseLink })]} />
          </section>
          <section aria-labelledby="sup-msgs" className="space-y-2">
            <h2 id="sup-msgs" className="font-bold text-gray-900">Messages and replies</h2>
            <DataTable name="supplier-messages" rows={data.messages} empty="No message yet. Messages are approved on the case."
                       columns={[col('at', 'When', undefined, { render: (r) => when(r.at) }), col('person', 'Person'), col('language', 'Language'), col('direction', 'Direction'),
                         col('text', 'Message', undefined, { render: (r) => <span>{r.text} {caseLink(r)}</span> })]} />
          </section>
        </>
      )}
    </Page>
  );
}

export function Deadlines() {
  const { data, error, loading, load } = useData('/api/deadlines');
  const rules = useData('/api/rules');
  const fee = rules.data?.rules.find((r) => r.id === 'gst.late_fee');
  const calendar = () => Object.assign(document.createElement('a'), { href: route('/api/deadlines.ics'), download: '' }).click();
  return (
    <Page title="Deadlines" sub="From the filing-calendar rule card. Check the portal for any extension." error={error} retry={load}
          actions={<button type="button" className={btn} onClick={calendar}>Add to calendar (.ics)</button>}>
      <DataTable name="deadlines" loading={loading} rows={data?.rows ?? []} columns={[col('client', 'Client', () => data.client), col('form', 'Return'), col('period', 'For'), date('due', 'Due'),
        col('days_left', 'Days left', undefined, { right: true, render: (r) => r.days_left < 0
          ? <strong className="text-red-700">{-r.days_left} day{r.days_left === -1 ? '' : 's'} past</strong>
          : r.days_left === 0 ? 'Due today' : r.days_left }),
        col('rule', 'Rule card', (r) => r.rule, { render: (r) => <span className="font-mono text-xs">{r.rule}</span> }),
        col('action', 'What to do', (r) => (r.days_left < 0 ? 'Due date has passed. Vouchsafe does not know if it was filed.'
          : 'Prepare the return pack; you file on the portal'), { render: (r) => (r.days_left < 0
          ? <span>Due date has passed. Vouchsafe does not know if it was filed.</span>
          : <a className="font-semibold text-accent-700 underline" href="#return-pack">Prepare the return pack</a>) })]} />
      <p className="text-sm text-gray-600">You file on the GST portal; Vouchsafe prepares the figures.</p>
      {fee && <RuleForm rule={fee} fold />}
    </Page>
  );
}

function Rules({ title, sub, pick }) {
  const { data, error, load } = useData('/api/rules');
  return (
    <Page title={title} sub={sub} error={error} retry={load}>
      {(data?.rules ?? []).filter((r) => pick(r.id)).map((r) => <RuleForm key={r.id} rule={r} />)}
    </Page>
  );
}
// One question for the trip, answered by three rule cards together: number format, validity and invoice age.
const TRIP_CHECKS = ['Number: the right number of digits for the date it was made',
  'Invoice age: the invoice is not more than 180 days old', 'Valid for: how long the bill lasts for the distance'];
// A filled-in trip to try the three checks with (fictional numbers).
const SAMPLE_TRIP = { ewb_no: '321009876543', doc_date: '2026-11-15', generate_on: '2026-11-19T10:30', distance_km: '430' };
// Each check's result as pass / fail / check, read from the rule card's value; validity has no pass or fail.
const tripBadge = (name, r) => {
  const ok = name === 'Number' ? r.value.valid_format : name === 'Invoice age' ? r.value.allowed : null;
  if (ok === null) return [r.verify ? 'warning' : 'info', `Until ${dmy(r.value.valid_through_date)}${r.verify ? '; a CA still has to confirm this rule' : ''}`];
  return ok ? ['success', 'Pass'] : ['danger', 'Fail'];
};

function TripCheck() {
  const [v, setV] = useState({ ewb_no: '', doc_date: '', generate_on: '', distance_km: '' });
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const set = (k) => (e) => { setV((x) => ({ ...x, [k]: e.target.value })); setOut(null); };
  const run = async (e) => {
    e.preventDefault();
    try {
      const day = v.generate_on.slice(0, 10);
      const [n, a, t] = await Promise.all([
        post('/api/rules/ewb.number_format', { inputs: { ewb_no: v.ewb_no }, on: day }),
        post('/api/rules/ewb.doc_age', { inputs: { doc_date: v.doc_date, generate_on: day }, on: day }),
        post('/api/rules/ewb.validity', { inputs: { validity_start_at: v.generate_on, distance_km: Number(v.distance_km) }, on: day })]);
      setOut([['Number', n], ['Invoice age', a], ['Valid for', t]]); setError(null);
    } catch (x) { setError(x.message); setOut(null); }
  };
  const field = (k, label, type = 'text') => <label className="block text-sm font-semibold text-gray-800">{label}<input required type={type} inputMode={k === 'distance_km' ? 'numeric' : undefined} className="form-input-base mt-1 w-full" value={v[k]} onChange={set(k)} /></label>;
  return (
    <form onSubmit={run} className="card space-y-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-bold text-gray-900">Is this e-way bill valid for this trip?</h2>
        <button type="button" onClick={() => { setV(SAMPLE_TRIP); setOut(null); setError(null); }} className="min-h-10 rounded-lg border border-gray-300 px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50">Try a sample trip</button>
      </div>
      <ol className="list-decimal space-y-0.5 pl-5 text-sm text-gray-800">{TRIP_CHECKS.map((t) => <li key={t}>{t}</li>)}</ol>
      <div className="grid gap-3 sm:grid-cols-2">
        {field('ewb_no', 'E-way bill number')}{field('doc_date', 'Invoice date', 'date')}
        {field('generate_on', 'E-way bill made on', 'datetime-local')}{field('distance_km', 'Distance (km)')}
      </div>
      <button type="submit" className="min-h-10 rounded-lg bg-accent-600 px-4 text-sm font-semibold text-white hover:bg-accent-700">Check all three</button>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div role="status">{out && <ul className="space-y-1 rounded-lg border border-gray-300 p-3 text-sm text-gray-900">
        {out.map(([name, r]) => { const [tone, word] = tripBadge(name, r);
          return <li key={name} className="flex flex-wrap items-baseline gap-2"><Badge variant={tone} size="xs">{word}</Badge><span><b>{name}:</b> {r.explanation} <span className="text-gray-600">({r.citations.join(' · ')})</span></span></li>; })}</ul>}</div>
      <p className="text-xs text-gray-600">A calculation from rule cards, not legal advice. The vehicle-number check is under Other e-way checks.</p>
    </form>
  );
}

// Draft an e-way bill from a purchase bill (gstagent/ewaybill.py): checked by rule cards, the number SIMULATED.
const SAMPLE_DRAFT = { hsn: '8413', vehicle_no: 'TN38AB1234', from_pin: '641001', to_pin: '570001', distance_km: '205' };
function EwayDraft() {
  const { data, error: loadError } = useData('/api/eway/bills');
  const [v, setV] = useState({ bill_id: '', hsn: '', vehicle_no: '', from_pin: '', to_pin: '', distance_km: '', generate_on: '' });
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const bills = data?.bills ?? [];
  const bill = bills.find((b) => b.bill_id === v.bill_id);
  const set = (k) => (e) => { const x = e.target.value; setOut(null);
    setV((o) => ({ ...o, [k]: x, ...(k === 'bill_id' ? { hsn: bills.find((b) => b.bill_id === x)?.hsn || o.hsn } : {}) })); };
  const run = async (e) => {
    e.preventDefault();
    try { setOut(await post('/api/eway/draft', { ...v, distance_km: Number(v.distance_km), generate_on: v.generate_on || `${data.today}T10:30` })); setError(null); }
    catch (x) { setError(x.message); setOut(null); }
  };
  const download = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([out.json], { type: 'application/json' }));
    a.download = `eway-draft-${out.invoice_no.replace(/[^A-Za-z0-9]+/g, '-')}-SIMULATED.json`; a.click(); URL.revokeObjectURL(a.href);
  };
  const field = (k, label, extra = {}) => <label className="block text-sm font-semibold text-gray-800">{label}<input required className="form-input-base mt-1 w-full" value={v[k]} onChange={set(k)} {...extra} /></label>;
  const NEED = { yes: 'needs one', check_state: "check the state's limit", no: 'under ₹50,000' };
  return (
    <form onSubmit={run} className="card space-y-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-bold text-gray-900">Draft an e-way bill from a bill</h2>
        <button type="button" onClick={() => { setV((o) => ({ ...o, ...SAMPLE_DRAFT, bill_id: o.bill_id || bills[0]?.bill_id || '' })); setOut(null); setError(null); }}
                className="min-h-10 rounded-lg border border-gray-300 px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50">Try a sample trip</button>
      </div>
      <p className="text-sm text-gray-700">For goods held without one: the shop, as the buyer, may make the e-way bill. Every field is checked before a number is shown.</p>
      {loadError && <p role="alert" className="text-sm text-red-700">{loadError}</p>}
      <label className="block text-sm font-semibold text-gray-800">Bill
        <select required className="form-input-base mt-1 w-full" value={v.bill_id} onChange={set('bill_id')}>
          <option value="">Choose a bill (largest first)</option>
          {bills.map((b) => <option key={b.bill_id} value={b.bill_id}>{b.supplier} · {b.invoice_no} · {money(b.value)} · {NEED[b.needed]}</option>)}
        </select></label>
      <div className="grid gap-3 sm:grid-cols-2">
        {field('hsn', 'HSN code (from the bill)', { inputMode: 'numeric' })}{field('vehicle_no', 'Vehicle number', { autoCapitalize: 'characters' })}
        {field('from_pin', 'PIN where the goods start', { inputMode: 'numeric' })}{field('to_pin', 'PIN of the shop', { inputMode: 'numeric' })}
        {field('distance_km', 'Distance (km)', { inputMode: 'numeric' })}
        <label className="block text-sm font-semibold text-gray-800">Make it on<input type="datetime-local" className="form-input-base mt-1 w-full" value={v.generate_on || (data ? `${data.today}T10:30` : '')} onChange={set('generate_on')} /></label>
      </div>
      <button type="submit" disabled={!bill} className="min-h-10 rounded-lg bg-accent-600 px-4 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-50">Check and draft</button>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div role="status">{out && (
        <div className="space-y-3 rounded-lg border border-gray-300 p-3 text-sm text-gray-900">
          <ul className="space-y-1">{out.checks.map((c) => { const [tone, word] = CHECK_RESULT[c.result];
            return <li key={c.check} className="flex flex-wrap items-baseline gap-2"><Badge variant={tone} size="xs">{word}</Badge><span><b>{c.label}:</b> {c.why} <span className="text-gray-600">({c.rule})</span></span></li>; })}</ul>
          {out.validity && <p><b>Valid until</b> {dmy(out.validity.valid_through_date)} midnight ({out.validity.days} day{out.validity.days > 1 ? 's' : ''}){out.validity.verify && '; a CA still has to confirm this rule'}.</p>}
          {out.ready ? (
            <div className="space-y-2 rounded-lg bg-amber-50 p-3">
              <p className="font-mono text-base font-bold">{out.number} <Badge variant="warning" size="xs">SIMULATED</Badge></p>
              <p className="text-amber-900">{out.simulated}</p>
              <button type="button" onClick={download} className="min-h-10 rounded-lg border border-gray-400 bg-white px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50">Download portal JSON</button>
            </div>
          ) : <p className="font-semibold text-red-800">Fix the failed checks above; no draft until every check passes.</p>}
        </div>)}</div>
    </form>
  );
}

export function Eway() {
  const rules = useData('/api/rules');
  return (
    <Page title="E-way bill" sub="Draft one from a bill, check a trip, or open a single rule card." error={rules.error} retry={rules.load}>
      <EwayDraft />
      <TripCheck />
      <details className="card p-4"><summary className="min-h-8 cursor-pointer font-semibold text-gray-900">Other e-way checks</summary>
        <div className="mt-3 space-y-4">{(rules.data?.rules ?? []).filter((r) => r.id.startsWith('ewb.')).map((r) => <RuleForm key={r.id} rule={r} />)}</div></details>
    </Page>
  );
}

// TDS on contract work (transport, repairs, job work): first whether this business deducts at all, then how much.
export function Tds() {
  const rules = useData('/api/rules');
  const list = ['tds.deductor_gate', 'tds.contractor'].map((i) => rules.data?.rules.find((r) => r.id === i)).filter(Boolean);
  return (
    <Page title="TDS on contract work" sub="Whether this business has to deduct TDS, and how much on a contractor's bill. Buying goods is not contract work." error={rules.error} retry={rules.load}>
      {list.map((r) => <RuleForm key={r.id} rule={r} initial={r.id === 'tds.contractor' ? { payee_has_pan: true } : {}} />)}
    </Page>
  );
}

const CHECK_37A = ['Whether the supplier filed GSTR-3B by the cut-off (look at the portal)', 'That this is the same invoice number and date as in the books'];

// Rule 37A, filled in from a case when one is named (#notices?case=...). The rest stays as rule cards.
export function Notices() {
  useHash();
  const id = splitHash(window.location.hash).params.get('case');
  const c = useData(id ? `/api/cases/${encodeURIComponent(id)}` : null);
  const f = c.data?.facts;
  const rules = useData('/api/rules');
  const list = ['itc.rule_37a', 'gst.drc01c_trigger', 'demand.section'].map((i) => rules.data?.rules.find((r) => r.id === i)).filter(Boolean);
  const prefill = f?.invoice_date ? { invoice_date: f.invoice_date } : null;
  return (
    <Page title="Rule 37A and notices" sub="Reversal dates, the DRC-01C check and which section applies. For the CA to read, not advice." error={rules.error || c.error} retry={rules.load}>
      {id && f && <p className="text-sm text-gray-800">For {f.supplier}, invoice {f.invoice_no}. <a className="font-semibold text-accent-700 underline" href={caseHref(id)}>Back to the case</a></p>}
      {list.map((r) => (r.id === 'itc.rule_37a' ? <RuleForm key={`${r.id}-${id}-${!!f}`} rule={r} prefill={prefill} checks={id ? CHECK_37A : null} /> : <RuleForm key={r.id} rule={r} fold />))}
    </Page>
  );
}

const WHO = { missing_in_books: [Store, 'Shop'], missing_in_2b: [Truck, 'Supplier'], amount_mismatch: [Truck, 'Supplier'], duplicate_in_books: [Scale, 'CA'] };
const TODO = { missing_in_books: 'Get the bill from the shop', missing_in_2b: 'Supplier has to report it', amount_mismatch: 'Supplier or shop has to correct it', duplicate_in_books: 'Remove the second entry' };

const CHECK_RESULT = { pass: ['success', 'Pass'], fail: ['danger', 'Fail'], check: ['warning', 'Check'], cant_tell: ['neutral', "Can't tell"] };

const FIELD = { supplier_name: 'Supplier', supplier_gstin: 'Supplier GSTIN', buyer_gstin: 'Buyer GSTIN', doc_type: 'Document type',
  invoice_no: 'Invoice number', invoice_date: 'Invoice date', invoice_date_printed: 'Date as printed', place_of_supply: 'Place of supply (state code)',
  hsn: 'HSN codes', taxable_value: 'Taxable value', rate: 'GST rate (%)', igst: 'IGST', cgst: 'CGST', sgst: 'SGST', total: 'Grand total',
  rates: 'All rates on the bill (%)', other_charges: 'Other charges', item_lines: 'Item rows (qty × price = amount)',
  amount_in_words: 'Amount in words' };

// "120|62.50|7500.00;40|175|7000" as the reader returns it, one printed row per line
const itemRows = (v) => v.split(';').map((r) => r.split('|')).map((c) => (c.length === 3 ? `${c[0]} × ${c[1]} = ${c[2]}` : c.join(' '))).join('\n');

// One bill: the photo beside what was read from it, the GSTIN check, the failed checks and the GSTR-2B match.
function BillReview({ id }) {
  const { data, error, load } = useData(`/api/bills/${encodeURIComponent(id)}`);
  const photo = route(`/api/bills/${encodeURIComponent(id)}/photo`);
  const g = data?.gstin;
  const names = Object.fromEntries(TABS);
  return (
    <Page title={`Bill ${id}`} sub="The photo beside what was read from it. Unclear fields stay blank: ask the shop for a clearer photo." error={error} retry={load}
          actions={<a className={`${btn} inline-flex items-center`} href="#bills">Back to the bill inbox</a>}>
      {data && (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <figure className="card p-2 lg:sticky lg:top-2">
            {!data.photo ? <p className="p-4 text-sm text-gray-700">The photo is no longer kept: the demo keeps only the latest photos.</p>
              : data.media_type === 'application/pdf'
              ? <a className="font-semibold text-accent-700 underline" href={photo} target="_blank" rel="noreferrer">Open the bill (PDF)</a>
              : <img src={photo} alt={`Bill ${id} as the shop sent it`} className="w-full rounded-lg" />}
            <figcaption className="px-1 pt-1 text-xs text-gray-600">Sent {dmy(data.at)}</figcaption>
          </figure>
          <div className="space-y-4">
            <section className={`rounded-lg p-3 text-sm ${data.case_id || !data.read ? 'bg-amber-50 text-amber-900' : 'bg-emerald-50 text-emerald-800'}`} aria-label="What came of it">
              <p className="font-semibold">{data.outcome}</p>
              {data.case_id && <a className="font-semibold text-accent-700 underline" href={caseHref(data.case_id)}>Open its case</a>}
            </section>
            <section className="card p-4" aria-labelledby="read">
              <h2 id="read" className="mb-2 font-bold text-gray-900">Read from the photo</h2>
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
                {data.fields.map((f) => (
                  <React.Fragment key={f.key}>
                    <dt className="text-gray-600">{FIELD[f.key] ?? f.key}</dt>
                    <dd className="whitespace-pre-line break-words text-gray-900">{f.unclear
                      ? <span className="rounded bg-amber-100 px-1 font-semibold text-amber-900">Unclear, left blank</span>
                      : f.key === 'item_lines' && f.value ? itemRows(f.value) : f.value}</dd>
                  </React.Fragment>
                ))}
              </dl>
            </section>
            {data.checklist?.length > 0 && (
              <section className="card p-4" aria-labelledby="checklist">
                <h2 id="checklist" className="mb-2 font-bold text-gray-900">Checks on this bill</h2>
                <ul className="space-y-1.5 text-sm">
                  {data.checklist.map((c) => { const [tone, word] = CHECK_RESULT[c.result];
                    return <li key={c.check} className="flex items-baseline gap-2"><Badge variant={tone} size="xs">{word}</Badge>
                      <span><b className="text-gray-900">{c.label}.</b> {c.result !== 'pass' && <span className="text-gray-800">{c.why}</span>}
                        {c.rule && <span className="text-xs text-gray-600"> ({c.rule})</span>}</span></li>; })}
                </ul>
              </section>
            )}
            <section className="card p-4" aria-labelledby="gstin">
              <h2 id="gstin" className="mb-1 font-bold text-gray-900">GSTIN check</h2>
              {!g ? <p className="text-sm text-gray-700">No supplier GSTIN could be read.</p>
                : <p className={`text-sm ${g.valid ? 'text-emerald-800' : 'text-red-800'}`}>
                    <span className="font-mono">{g.gstin}</span>: {g.valid ? `valid (checksum agrees${g.state_code ? `, state code ${g.state_code}` : ''})` : `not valid: ${g.reason}`}{g.repaired && ' (one character repaired: confirm with the supplier)'}
                  </p>}
            </section>
            <section className="card p-4" aria-labelledby="match">
              <h2 id="match" className="mb-1 font-bold text-gray-900">Against GSTR-2B</h2>
              {!data.match ? <p className="text-sm text-gray-700">Not matched: the bill could not be read well enough to check.</p> : (
                <>
                  <p className="text-sm text-gray-900"><strong>{names[data.match.status] ?? data.match.status}.</strong> {data.match.reason}</p>
                  {data.gstr2b && (
                    <p className="mt-1 text-sm text-gray-700">In GSTR-2B: {data.gstr2b.supplier}, invoice {data.gstr2b.invoice_no} of {dmy(data.gstr2b.date)},
                      taxable {money(data.gstr2b.taxable)}, GST {money(data.gstr2b.tax)}.</p>
                  )}
                </>
              )}
            </section>
            {data.checks.length > 0 && (
              <section className="card p-4" aria-labelledby="checks">
                <h2 id="checks" className="mb-1 font-bold text-gray-900">For the CA</h2>
                <ul className="space-y-2 text-sm">
                  {data.checks.map((c, i) => <li key={i}><strong>{c.issue}.</strong> {c.reason} <span className="text-gray-700">Next: {c.recommended_action}</span></li>)}
                </ul>
              </section>
            )}
          </div>
        </div>
      )}
    </Page>
  );
}

export function Bills() {
  const hash = useHash();
  const open = hash.match(/^#bill\/(.+)$/)?.[1];
  return open ? <BillReview key={open} id={safeDecode(open) ?? open} /> : <BillInbox />;
}

function BillInbox() {
  const { data, error, setError, load, loading } = useData('/api/bills');
  const [busy, setBusy] = useState(false);
  const act = async (fn) => {
    setBusy(true);
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); load(); }
  };
  const read = async (name) => {
    const r = await fetch(route(`/api/bills/samples/${name}`));
    await uploadBill(new File([await r.blob()], `${name}.png`, { type: 'image/png' }));
  };
  const sample = (name) => act(() => read(name));
  const reviewed = data?.bills.find((b) => b.photo_id);
  return (
    <Page title="Bill inbox" sub="Every bill photo from the shop, and what came of it. Unclear fields stay blank." error={error} retry={load}>
      <BillUpload busy={busy} act={act} onOpen={() => {}} />
      {data?.samples?.length > 0 && (
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Try a sample bill">
          <span className="text-sm text-gray-700">No photo to hand? Add a sample bill to this client (fictional):</span>
          {data.samples.map((x) => (
            <button key={x.name} type="button" disabled={busy} onClick={() => sample(x.name)}
                    className="min-h-8 rounded-full border border-gray-400 px-3 text-sm text-gray-800 hover:bg-gray-50 disabled:opacity-50">{x.label}</button>
          ))}
          {reviewed && (  // only opens a bill: looking never adds one
            <a href={`#bill/${encodeURIComponent(reviewed.photo_id)}`}
               className="inline-flex min-h-8 items-center rounded-full border border-gray-400 px-3 text-sm text-gray-800 hover:bg-gray-50">Open a bill already reviewed</a>
          )}
        </div>
      )}
      <DataTable name="bill-inbox" loading={loading} rows={data?.bills ?? []} empty="No bill photos yet. Add a photo or try a sample above."
                 columns={[col('outcome', 'What came of it', undefined, { render: (r) => <span>{r.outcome}
                   {r.filename && <span className="block text-xs text-gray-600">File: {r.filename}</span>}
                   {!r.bill_id && <span className="block text-xs text-gray-700">Send a clearer photo with <b>Add a bill photo</b> above.</span>}</span> }), col('supplier', 'Supplier', (r) => r.supplier ?? ''), col('invoice_no', 'Invoice', (r) => r.invoice_no ?? ''),
                   date('date', 'Date'), amount('tax', 'GST'), col('case_id', 'Case', (r) => r.case_id ?? '', { render: caseLink }),
                   col('photo_id', 'Bill', (r) => r.photo_id ?? '', { render: (r) => r.photo_id && <a className="font-semibold text-accent-700 underline" href={`#bill/${encodeURIComponent(r.photo_id)}`}>Review</a> })]} />
    </Page>
  );
}

export function Missing() {
  const { data, error, loading, load } = useData('/api/reconcile');
  const rows = (data?.rows ?? []).filter((r) => TODO[r.status]);
  return (
    <Page title="Still missing this month" sub="What is left before the books and GSTR-2B agree." error={error} retry={load}>
      <DataTable name="still-missing" loading={loading} rows={rows} rowKey={(r) => (r.books ?? r.gstr2b).invoice_no} empty="Every bill in the books is in GSTR-2B." emptyAction={{ label: 'See Reconciliation', href: '#reconcile' }} columns={[col('todo', 'To do', (r) => TODO[r.status]), col('who', 'Who acts', (r) => WHO[r.status][1], { render: (r) => { const [Icon, who] = WHO[r.status]; return <span className="inline-flex items-center gap-1"><Icon aria-hidden="true" className="h-4 w-4" />{who}</span>; } }), col('supplier', 'Supplier'),
        col('invoice', 'Invoice', (r) => (r.books ?? r.gstr2b).invoice_no, { render: (r) => { const n = (r.books ?? r.gstr2b).invoice_no; return r.status === 'duplicate_in_books' ? <a className="font-semibold text-accent-700 underline" href={`#reconcile?row=${n}`}>{n}</a> : n; } }), orDash('book_gst', 'Book GST', (r) => r.books?.tax), orDash('gstr2b_gst', 'GSTR-2B GST', (r) => r.gstr2b?.tax),
        orDash('held', 'Held back', (r) => (/^0(\.0+)?$/.test(r.at_risk) ? null : r.at_risk)), col('case', 'Case', (r) => r.case_id ?? '', { render: caseLink })]} />
    </Page>
  );
}

const orDash = (key, label, get = (r) => r[key]) => col(key, label, get, { right: true, render: (r) => (get(r) == null ? '–' : money(get(r))) });

// GSTR-3B draft: Table 4 from the Return pack figures (gstagent/gstr3b.py); every other table says what it needs.
export function Gstr3b() {
  const { data, error, loading, load } = useData('/api/gstr3b');
  const a5 = data?.table4.find((r) => r.code === '4(A)(5)');
  return (
    <Page title="GSTR-3B draft" sub="The form's tables, filled only from figures Vouchsafe has. A line without data says what it needs." error={error} retry={load}>
      {data && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{data.simulated} Period {data.period.slice(0, 2)}-{data.period.slice(2)}.</p>}
      <section aria-labelledby="t4" className="space-y-2">
        <h2 id="t4" className="font-bold text-gray-900">Table 4: Eligible ITC</h2>
        <DataTable name="gstr3b-table4" loading={loading} rows={data?.table4 ?? []} rowKey={(r) => r.code} columns={[
          col('code', 'Table', undefined, { render: (r) => <span className="whitespace-nowrap font-semibold">{r.code}</span> }), col('label', 'Details'),
          orDash('igst', 'IGST'), orDash('cgst', 'CGST'), orDash('sgst', 'SGST'), orDash('cess', 'Cess'),
          col('source', 'Where it comes from', (r) => [r.source, r.note].filter(Boolean).join(' '), { render: (r) => <span className="text-gray-700">{r.source}{r.note && <span className="block text-xs">{r.note}</span>}</span> })]} />
        <p className="text-xs text-gray-700">A line with "No data in Vouchsafe" (imports, reverse charge, ISD, reclaims) is entered by the CA on the portal if it applies to this client.</p>
        {a5?.bills?.length > 0 && (
          <details className="card p-4"><summary className="min-h-8 cursor-pointer font-semibold text-gray-900">The {a5.bills.length} bills in 4(A)(5)</summary>
            <div className="mt-3"><DataTable name="gstr3b-4a5-bills" rows={a5.bills} columns={[col('supplier', 'Supplier'), col('invoice_no', 'Invoice'), date('date', 'Date'), amount('book_gst', 'GST')]} /></div>
          </details>)}
      </section>
      {data?.not_in_4a.length > 0 && (
        <section aria-labelledby="not4a" className="space-y-2">
          <h2 id="not4a" className="font-bold text-gray-900">Not in 4(A)(5), and why</h2>
          <DataTable name="gstr3b-not-in-4a" rows={data.not_in_4a} columns={[col('line', 'Line', undefined, { render: (r) => <a className="font-semibold text-accent-700 underline" href="#return-pack">{r.line}</a> }),
            col('bills', 'Bills', undefined, { right: true }), amount('gst', 'GST'), col('why', 'Why')]} />
        </section>)}
      {data && (
        <section aria-labelledby="others" className="space-y-2">
          <h2 id="others" className="font-bold text-gray-900">Other tables</h2>
          <ul className="grid gap-2 sm:grid-cols-2">{data.other.map((t) => (
            <li key={t.table} className="card p-3 text-sm"><p className="font-semibold text-gray-900">{t.table} · {t.title}</p><p className="text-gray-700">Needs: {t.needs}</p></li>))}
          </ul>
        </section>)}
    </Page>
  );
}

// The return pack: the GSTR-3B input-credit figure, then every bill not in it and why (gstagent/credit.py names them).
export function ReturnPack() {
  const { data, error, loading, load } = useData('/api/reconcile');
  const [back, setBack] = useState(null);
  const [shown, setShown] = useState(null);  // the kind of line whose bills are listed
  useEffect(() => { getReadback().then(setBack).catch(() => setBack(null)); }, []);
  const itc = data?.itc ?? [];
  const line = itc.find((l) => l.kind === shown);
  const bills = col('bills', 'Bills', undefined, { right: true, render: (r) => (
    <button type="button" aria-expanded={shown === r.kind} onClick={() => setShown(shown === r.kind ? null : r.kind)}
            className="font-semibold text-accent-700 underline">{r.bills} {shown === r.kind ? '(hide)' : '(see them)'}</button>) });
  return (
    <Page title="Return pack" sub="The input-credit figures for GSTR-3B, prepared for the CA. Nothing is filed." error={error} retry={load}>
      <section aria-labelledby="rp-3b" className="space-y-2">
        <h2 id="rp-3b" className="font-bold text-gray-900">For GSTR-3B</h2>
        <DataTable name="return-pack" loading={loading} rows={itc.filter((l) => l.kind === 'ready')} columns={[
          col('line', 'Input tax credit'), bills, amount('igst', 'IGST'), amount('cgst', 'CGST'), amount('sgst', 'SGST'),
          amount('book_gst', 'Total GST'), col('why', 'What it is')]} />
      </section>
      <section aria-labelledby="rp-rest" className="space-y-2">
        <h2 id="rp-rest" className="font-bold text-gray-900">Not in that figure, and why</h2>
        <DataTable name="return-pack-not-claimed" loading={loading} rows={itc.filter((l) => l.kind !== 'ready')}
                   empty="Every bill in the books is ready to claim." columns={[col('line', 'What'), bills,
            orDash('book_gst', 'Book GST'), orDash('gstr2b_gst', 'GSTR-2B GST'), orDash('held', 'Held back'), col('why', 'Why')]} />
        <p className="text-sm text-gray-600">GST at stake on the Cases page is the held-back GST plus the GST on portal
          invoices with no bill, on the cases still open.</p>
      </section>
      {line && (
        <section className="space-y-2">
          <h2 className="font-bold text-gray-900">{line.line}: {line.bills} bills</h2>
          <DataTable name="return-pack-bills" rows={line.list} empty="No bills on this line." columns={[col('supplier', 'Supplier'),
            col('invoice_no', 'Invoice'), date('date', 'Date'), orDash('book_gst', 'Book GST'), orDash('gstr2b_gst', 'GSTR-2B GST'),
            orDash('held', 'Held back'), col('case_id', 'Case', (r) => r.case_id ?? '', { render: caseLink })]} />
        </section>
      )}
      {back && (
        <section className="card p-4">
          <h2 className="mb-2 font-bold text-gray-900">In the owner's words</h2>
          <p lang={htmlLang(back.lang)} className="whitespace-pre-line text-sm text-gray-900">{back.text}</p>
        </section>
      )}
    </Page>
  );
}

const TRACE_STATE = { done: [Check, 'text-emerald-700 bg-emerald-50', 'Done'], no: [Minus, 'text-gray-600 bg-gray-100', 'None'],
  not_yet: [Clock, 'text-amber-800 bg-amber-50', 'Not yet'] };

// Trace this bill: one case from the bill to the audit trail (#trace?case=...); without a case, the cases to pick from.
export function Trace() {
  useHash();
  const id = splitHash(window.location.hash).params.get('case');
  const t = useData(id ? `/api/cases/${encodeURIComponent(id)}/trace` : null);
  const list = useData(id ? null : '/api/cases');
  const f = t.data?.facts;
  return (
    <Page title="Trace a bill" sub="One bill from the photo to the audit trail: each step, when it happened and where it is recorded."
          error={t.error || list.error} retry={id ? t.load : list.load}
          actions={id && <a className={`${btn} inline-flex items-center`} href={caseHref(id)}>Open the case</a>}>
      {!id && list.data && (
        <ul className="card divide-y divide-gray-100">{list.data.cases.map((c) => (
          <li key={c.case_id}><a className="flex min-h-11 items-center justify-between gap-3 px-4 py-2 hover:bg-gray-50" href={`#trace?case=${encodeURIComponent(c.case_id)}`}>
            <span><span className="font-semibold text-gray-900">{c.title ?? c.case_id}</span> <span className="text-xs text-gray-600">{c.workflow}</span></span>
            <span className="text-sm font-semibold text-accent-700">Trace</span></a></li>))}
        </ul>)}
      {t.data && (
        <>
          <p className="text-base text-gray-900"><b>{f.supplier ?? f.ctin}</b>{f.invoice_no ? ` · invoice ${f.invoice_no}` : ''}{f.invoice_date ? ` · dated ${dmy(f.invoice_date)}` : ''}
            <span className="text-sm text-gray-600"> · {WORKFLOW[t.data.workflow]?.label ?? t.data.workflow} ({STATUS[t.data.status]?.label ?? t.data.status})</span></p>
          <ol className="card divide-y divide-gray-100">
            {t.data.steps.map((x, i) => { const [Icon, tone, word] = TRACE_STATE[x.state];
              return (
                <li key={x.step} className="flex gap-3 px-4 py-3">
                  <span className={`mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full ${tone}`} title={word}><Icon className="h-4 w-4" aria-hidden="true" /></span>
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-gray-900">{i + 1}. {x.step} <span className="sr-only">({word})</span>
                      {x.at && <span className="ml-2 text-xs font-normal text-gray-600">{istDate(x.at)} {istTime(x.at)}</span>}</p>
                    <p className={`text-sm [overflow-wrap:anywhere] ${x.state === 'done' ? 'text-gray-900' : 'text-gray-700'}`}>{x.text}</p>
                    <p className="text-xs text-gray-600">Source: {x.href ? <a className="font-semibold text-accent-700 underline" href={x.href}>{x.source}</a> : x.source}</p>
                  </div>
                </li>); })}
          </ol>
        </>)}
    </Page>
  );
}

export function Audit() {
  const { data, error, loading, load } = useData('/api/audit');
  const [said, setSaid] = useState('');
  const [who, setWho] = useState('All');
  useHash();
  const asked = splitHash(window.location.hash).params.get('case');  // from a case's "See it in the audit trail"
  const rows = (data?.events ?? []).filter((r) => (!asked || r.case_id === asked) && (who === 'All' || whoOf(r) === who));
  const check = async (file) => {
    try {
      const copy = JSON.parse(await file.text());
      const r = await post('/api/audit/verify', { events: copy.events, fingerprint: copy.fingerprint });
      setSaid(r.ok ? 'The copy agrees with its fingerprint.' : `Changed: it stops agreeing at event ${r.first_bad + 1}.`);
    } catch (e) { setSaid(`Could not check that file: ${e.message}`); }
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' }));
    Object.assign(document.createElement('a'), { href: url, download: 'audit-trail.json' }).click();
    URL.revokeObjectURL(url);
  };
  return (
    <Page title="Audit trail" sub="Every event, each carrying the fingerprint of the one before. Verifying a copy shows the history was not edited since it was exported; it does not show that a figure is right." error={error} retry={load}
          actions={<>
            <button type="button" className={btn} disabled={!data} onClick={download}>Download</button>
            <label className={`${btn} inline-flex cursor-pointer items-center focus-within:outline-2`}>Verify a copy<input type="file" accept="application/json" className="sr-only" onChange={(e) => e.target.files[0] && check(e.target.files[0])} /></label>
          </>}>
      <p role="status" className="text-sm font-semibold text-gray-900">{said}</p>
      {data && <p className="text-xs text-gray-600">Fingerprint: <span className="break-all font-mono">{data.fingerprint}</span></p>}
      {asked && <p className="flex flex-wrap gap-x-4 text-base text-gray-900"><b>Invoice {invoiceOf({ case_id: asked, summary: '' }) || '(supplier case)'}</b>
        <a className="font-semibold text-accent-700 underline" href={caseHref(asked)}>Back to the case</a><a className="font-semibold text-accent-700 underline" href="#audit">Show every case</a></p>}
      <div role="group" aria-label="Who" className="no-print flex flex-wrap gap-2">
        {['All', ...Object.values(WHO_DID).filter((v, i, a) => a.indexOf(v) === i)].map((w) => (
          <button key={w} type="button" aria-pressed={who === w} onClick={() => setWho(w)}
                  className={`min-h-8 rounded-full border px-3 text-sm font-semibold ${who === w ? 'border-accent-600 bg-accent-600 text-white' : 'border-gray-400 bg-white text-gray-800'}`}>{w}</button>
        ))}
      </div>
      <DataTable name="audit" loading={loading} rows={rows}
                 empty={who === 'All' ? 'Nothing recorded yet.' : <>No events by {who} for this client this month.
                   <button type="button" onClick={() => setWho('All')} className="font-semibold text-accent-700 underline">Clear the filter</button></>}
                 columns={[
        col('at', 'When', undefined, { render: (r) => <span className="whitespace-nowrap">{when(r.at)}</span> }), col('who', 'Who', whoOf), col('kind', 'Action', (r) => historyLine(r) ?? r.summary),
        col('invoice', 'Invoice', invoiceOf, { render: (r) => (r.case_id ? <a className="font-semibold text-accent-700 underline" href={caseHref(r.case_id)}>{invoiceOf(r) || r.case_id}</a> : '') }),
        col('summary', 'Reason', (r) => r.summary),
        col('hash', 'Fingerprint', (r) => r.hash, { render: (r) => <details><summary className="cursor-pointer text-xs font-semibold text-accent-700">Show</summary>
          <p className="mt-1 break-all font-mono text-xs">{r.hash}</p><p className="text-xs text-gray-600">after <span className="break-all font-mono">{r.prev.slice(0, 12)}…</span></p></details> })]} />
    </Page>
  );
}

export function Conversations() {
  const { data, error, loading, load } = useData('/api/conversations');
  return (
    <Page title="Conversations" sub="Every message sent and reply heard, across cases." error={error} retry={load}>
      <DataTable name="conversations" loading={loading} rows={data?.messages ?? []} empty="No messages yet. Approve a question on a case; it and every reply show here." emptyAction={{ label: 'Open the CA\'s day', href: '#today' }}
                 columns={[col('at', 'When', undefined, { render: (r) => when(r.at) }), col('person', 'Person'), col('language', 'Language'), col('direction', 'Direction'),
                   col('text', 'Message', undefined, { render: (r) => <span>{r.text} {caseLink(r)}</span> })]} />
    </Page>
  );
}

function Assume({ label, value, set }) {
  return (
    <label className="block text-sm text-gray-800">{label}
      <input type="number" min="0" inputMode="numeric" value={value} onChange={(e) => set(e.target.value)}
             className="mt-1 block w-28 rounded-lg border border-gray-400 px-2 py-1 tabular-nums" />
    </label>
  );
}

export function Impact() {
  const { data, error, loading, load } = useData('/api/impact');
  const [cases, setCases] = useState('');
  const [byHand, setByHand] = useState('20');
  const [withUs, setWithUs] = useState('5');
  const n = cases === '' ? data?.cases ?? 0 : Number(cases);
  const minutes = n * (Number(byHand) - Number(withUs));  // negative when Vouchsafe would take longer: shown, not hidden
  return (
    <Page title="Impact" sub="What Vouchsafe did for this month, counted from the cases. Each figure says how it was counted." error={error} retry={load}>
      {loading && <p className="text-sm text-gray-600">Loading…</p>}
      {data && (
        <>
          <p className={`rounded-lg px-3 py-2 text-sm font-semibold ${data.real ? 'bg-emerald-50 text-emerald-800' : 'bg-amber-50 text-amber-900'}`}>
            Source: {data.source} (period {data.period.slice(0, 2)}-{data.period.slice(2)}).
          </p>
          <section aria-labelledby="measured">
            <h2 id="measured" className="mb-2 font-bold text-gray-900">Counted</h2>
            <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {data.rows.map((r) => (
                <li key={r.label} className="card p-4">
                  <p className="text-xs font-semibold text-gray-600">{r.label}</p>
                  <p className="font-display text-2xl font-bold tabular-nums text-gray-900">{r.value}</p>
                  <p className="mt-1 text-xs text-gray-600">{r.method} Sample: {r.n}.</p>
                </li>
              ))}
            </ul>
          </section>
          <section className="card p-4" aria-labelledby="field">
            <h2 id="field" className="font-bold text-gray-900">With a real CA</h2>
            <p className="text-sm text-gray-700">Not measured yet. The field run times one CA working a real client's month the usual way and with Vouchsafe; those minutes go here, with the number of cases they cover.</p>
          </section>
          <section className="card space-y-3 p-4" aria-labelledby="estimate">
            <h2 id="estimate" className="font-bold text-gray-900">Estimate: time saved</h2>
            <p className="text-sm text-gray-700">An estimate from the numbers below, not a measurement. Change them to match your practice.</p>
            <div className="flex flex-wrap gap-4">
              <Assume label="Cases a month" value={cases === '' ? String(data.cases) : cases} set={setCases} />
              <Assume label="Minutes per case today" value={byHand} set={setByHand} />
              <Assume label="Minutes per case with Vouchsafe" value={withUs} set={setWithUs} />
            </div>
            <p className="text-sm text-gray-900" aria-live="polite">
              {minutes >= 0
                ? <><span className="font-display text-2xl font-bold tabular-nums">{(minutes / 60).toFixed(1)} hours</span> saved a month</>
                : <><span className="font-display text-2xl font-bold tabular-nums">{-minutes} minutes</span> more a month, under these numbers</>}
              <span className="text-gray-600"> = {n} cases × ({byHand || 0} − {withUs || 0}) minutes{minutes >= 0 && " ÷ 60"}</span>
            </p>
          </section>
        </>
      )}
    </Page>
  );
}

const SCHEME = { regular_monthly: 'Monthly GSTR-3B', regular_qrmp: 'Quarterly (QRMP)' };
const PROVIDER = { gemini: 'Google Gemini (free tier)', groq: 'Groq (free tier)', claude: 'Anthropic Claude (paid)', lyzr: 'Lyzr Agent Studio' };

function Facts({ rows }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
      {rows.map(([k, v]) => <React.Fragment key={k}><dt className="text-gray-600">{k}</dt><dd className="break-words text-gray-900">{v ?? '–'}</dd></React.Fragment>)}
    </dl>
  );
}

// The client's settings: business details, who is asked in which language, invites, and the AI in use.
export function Settings({ demo }) {
  const { data, error, load } = useData('/api/settings');
  const [mode, setMode] = useState(null);
  useEffect(() => { if (!demo) getMode().then(setMode).catch(() => setMode(null)); }, [demo]);
  const b = data?.business;
  const ai = data?.ai;
  return (
    <Page title="Settings" sub={`This client's details, who Vouchsafe asks and in which language, and the AI in use.${demo ? ' Fictional client.' : ''}`} error={error} retry={load}>
      {data && (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <section className="card p-4" aria-labelledby="set-biz">
            <h2 id="set-biz" className="mb-2 font-bold text-gray-900">Business</h2>
            <Facts rows={[['Trade name', b.trade_name], ['Legal name', b.legal_name], ['GSTIN', <span className="font-mono">{b.gstin}</span>],
              ['State code', b.state_code], ['Return', SCHEME[b.scheme] ?? b.scheme], ['Month checked', `${b.period.slice(0, 2)}-${b.period.slice(2)}`],
              ['Last year turnover', money(b.turnover)], ['Owner\'s language', b.language]]} />
            <p className="mt-2 text-xs text-gray-600">From the client's profile, set when the client was added.</p>
          </section>
          <section className="card p-4" aria-labelledby="set-ai">
            <h2 id="set-ai" className="mb-2 font-bold text-gray-900">AI in use</h2>
            <Facts rows={[['Reads bills and replies with', ai.live ? (PROVIDER[ai.provider] ?? ai.provider ?? 'Not set') : 'No AI service: this server runs offline, on recorded replies'],
              ...(ai.model ? [['Model', ai.model]] : []), ['Paid key for real data', ai.paid ? 'Yes' : 'No']]} />
            <p className={`mt-2 rounded-lg p-2 text-xs ${ai.paid ? 'bg-emerald-50 text-emerald-800' : 'bg-amber-50 text-amber-900'}`}>
              A real client's bills and replies only go to an AI service on a paid key (PAID_LLM=yes): free tiers may use the data for training.
              {ai.paid ? ' This server has one.' : ' This server has none, so it uses fictional data only.'} The AI reads and translates; every figure comes from Vouchsafe's own rules.
            </p>
          </section>
          <section className="card p-4" aria-labelledby="set-people">
            <h2 id="set-people" className="mb-2 font-bold text-gray-900">People asked, and their language</h2>
            {data.people.length === 0 ? <p className="text-sm text-gray-700">Nobody yet: people are asked when a case opens.</p>
              : <Facts rows={data.people.map((p) => [p.who, p.language])} />}
          </section>
          {!demo && (
            <section className="card p-4" aria-labelledby="set-invite">
              <h2 id="set-invite" className="mb-2 font-bold text-gray-900">Invites</h2>
              <p className="text-sm text-gray-800">{mode?.signup_code
                ? 'Sign-up is invite-only: a new CA needs one of the invite codes set on the server (SIGNUP_CODES). Ask whoever runs the server for one.'
                : 'Sign-up is open on this server: no invite code is set. Set SIGNUP_CODES before it runs on a public address.'}</p>
            </section>
          )}
        </div>
      )}
      {data && (data.role === 'ca' || demo) && <Team sample={demo} />}
      {data && !demo && <People as="section" client={{ id: clientOnScreen(), name: b.trade_name }} />}
    </Page>
  );
}
