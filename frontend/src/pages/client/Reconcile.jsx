import React, { useState } from 'react';
import DataTable from '../../components/ui/DataTable';
import { useHash } from '../work/Today';
import { setHashParam, splitHash } from '../../route';
import Headline from '../../components/ui/Headline';
import { Chips, Page, TABS, caseLink, col, dmy, isZero, money, monthOf, plural, useData } from '../shared';

const SPLIT_TONE = { matched: 'success', partly: 'info', amount_mismatch: 'warning', missing_in_2b: 'danger', missing_in_books: 'danger', duplicate_in_books: 'warning' };
const TONE = { matched: 'bg-emerald-50 text-emerald-800', partly: 'bg-emerald-50 text-emerald-800', amount_mismatch: 'bg-amber-50 text-amber-900',
  missing_in_2b: 'bg-red-50 text-red-800', missing_in_books: 'bg-red-50 text-red-800', duplicate_in_books: 'bg-amber-50 text-amber-900' };

// Books, GSTR-2B and the difference per status; a status opens its invoices below.
function Summary({ lines, tab, setTab }) {
  const names = Object.fromEntries(TABS);
  const th = 'px-2 py-1 font-semibold';
  const cells = (d) => (<><td className="whitespace-nowrap px-2 py-1 text-right tabular-nums">{d.count}</td>
    <td className="whitespace-nowrap px-2 py-1 text-right tabular-nums">{money(d.taxable)}</td><td className="whitespace-nowrap px-2 py-1 text-right tabular-nums">{money(d.tax)}</td></>);
  return (
    <details className="card group overflow-x-auto p-0">
      <summary className="flex min-h-11 cursor-pointer items-center gap-2 px-4 font-bold text-gray-900">Totals by result: books, GSTR-2B and the difference</summary>
      <p className="px-4 text-xs text-gray-600">Difference = books minus GSTR-2B. Pick a result to see its invoices.</p>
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
    </details>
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
  const { data, error, failed, loading, load } = useData('/api/reconcile');
  const { data: m } = useData('/api/money');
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
    <Page title="Reconciliation" sub="The shop's purchase register beside GSTR-2B. Only what differs is highlighted." error={error} failed={failed} retry={load}>
      {data && m && (
        <Headline eyebrow={`${monthOf(data.period)} · books beside GSTR-2B`}
                  lead={problems.length ? `${rows.length - problems.length} of ${plural(rows.length, 'invoice')} match GSTR-2B. ${problems.length} need a look.` : `All ${plural(rows.length, 'invoice')} match GSTR-2B.`}
                  figures={[{ label: 'Ready to claim', value: money(m.ready.gst), tone: 'success', href: '#return-pack' },
                    ...(isZero(m.held.gst) ? [] : [{ label: 'Held back', value: money(m.held.gst), tone: 'warning', href: '#return-pack' }]),
                    ...(isZero(m.portal_only.gst) ? [] : [{ label: 'On the portal, no bill', value: money(m.portal_only.gst), tone: 'danger', href: '#missing' }]),
                    ...(isZero(m.later.gst) ? [] : [{ label: 'Comes in a later month', value: money(m.later.gst) }])]}
                  split={TABS.filter(([k]) => k !== 'all').map(([k, label]) => ({ key: k, label, tone: SPLIT_TONE[k], count: rows.filter((r) => r.status === k).length }))} />
      )}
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
