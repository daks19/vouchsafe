import React, { useState } from 'react';
import DataTable from '../../components/ui/DataTable';
import { useHash } from '../work/Today';
import { setHashParam, splitHash } from '../../route';
import Headline from '../../components/ui/Headline';
import { caseHref, clientPageHref } from '../../api';
import { ACTION, Chips, NextLink, Page, TABS, caseLink, col, dmy, isZero, money, monthOf, plural, shortDate, useData } from '../shared';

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

const NAMES = Object.fromEntries(TABS);
const RESULT_TONE = { amount_mismatch: 'text-amber-900', duplicate_in_books: 'text-amber-900', missing_in_2b: 'text-red-800', missing_in_books: 'text-red-800' };
const zero = (v) => /^-?0(\.0+)?$/.test(String(v ?? '0'));
const act = 'inline-flex min-h-8 items-center whitespace-nowrap rounded-lg bg-accent-800 px-3 text-sm font-semibold text-white hover:bg-accent-900';

// supplier and invoice together; the invoice number and date once, unless GSTR-2B has them differently
function Invoice({ r }) {
  const b = r.books, g = r.gstr2b, one = b ?? g;
  const apart = b && g && (b.invoice_no !== g.invoice_no || b.date !== g.date);
  return (
    <span>
      <span className="font-semibold text-gray-900">{r.supplier}</span>
      <span className="block whitespace-nowrap text-gray-700">{one.invoice_no} · {shortDate(one.date)}{apart && <span className="text-gray-600"> (books)</span>}</span>
      {apart && <span className="block whitespace-nowrap text-amber-900">{g.invoice_no} · {shortDate(g.date)} (GSTR-2B)</span>}
    </span>
  );
}

// the GST that matters: one figure when both agree, both and the gap when they do not
function Gst({ r }) {
  const b = r.books, g = r.gstr2b;
  const held = !zero(r.at_risk) && <span className="block font-semibold text-amber-900">{money(r.at_risk)} held back</span>;
  if (b && g && b.tax !== g.tax) return (
    <span className="whitespace-nowrap tabular-nums">{money(b.tax)} <span className="text-gray-600">books</span> · {money(g.tax)} <span className="text-gray-600">2B</span>{held}</span>
  );
  const one = (b ?? g).tax, where = !b ? 'on the portal only' : !g ? 'in books only' : '';
  if (!zero(r.at_risk) && Number(r.at_risk) === Number(one)) return (  // all of it held back: say the figure once
    <span className="whitespace-nowrap tabular-nums"><span className="font-semibold text-amber-900">{money(one)} held back</span>
      {where && <span className="block text-gray-600">{where}</span>}</span>
  );
  return <span className="whitespace-nowrap tabular-nums">{money(one)}{where && <span className="text-gray-600"> {where}</span>}{held}</span>;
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
      <p className="text-sm text-gray-900">{r.reason}{r.status === 'duplicate_in_books' && ' The copy is never claimed.'} {caseLink(r)}</p>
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
  const invoice = params.get('row');
  const caseId = params.get('case');
  const rows = data?.rows ?? [];
  const problem = (r) => !['matched', 'partly'].includes(r.status);
  const problems = rows.filter(problem);
  // a link to one row shows everything, so the row is there; so does a month with nothing wrong
  const usual = invoice || (data && !problems.length) ? 'all' : 'attention';
  const tab = asked === 'attention' || TABS.some(([k]) => k === asked) ? asked : usual;
  const setTab = (k) => { setHashParam('status', k, usual); setTick((n) => n + 1); };
  const matchingCase = Boolean(caseId && rows.some((r) => r.case_id === caseId));
  const fromCase = caseId && invoice;
  const focused = Boolean(invoice && (fromCase || params.get('focus') === 'invoice'));
  const focusedRows = focused ? rows.filter((r) => matchingCase ? r.case_id === caseId : [r.books?.invoice_no, r.gstr2b?.invoice_no].includes(invoice)) : null;
  const visibleRows = focusedRows ?? (tab === 'all' ? rows : tab === 'attention' ? problems : rows.filter((r) => r.status === tab));
  const linkedRow = focused && focusedRows.length !== 1 ? '' : matchingCase ? caseId : invoice;
  const rowKey = matchingCase ? (r) => r.case_id
    : (r) => r.gstr2b?.invoice_no === invoice ? invoice : (r.books ?? r.gstr2b).invoice_no;
  const side = (k, f, label) => col(`${k}.${f}`, label, (r) => r[k]?.[f], { hide: true });
  return (
    <Page title="Reconciliation" sub="Compare the purchase register with GSTR-2B and resolve differences." error={error} failed={failed} retry={load}
          actions={<NextLink href={fromCase ? caseHref(caseId) : clientPageHref('cases', problems.length ? { show: 'you' } : {})}>
            {fromCase ? 'Back to case' : 'Review cases'}
          </NextLink>}>
      {!focused && data && m && (
        <Headline eyebrow={`${monthOf(data.period)} · books beside GSTR-2B`}
                  lead={problems.length ? `${rows.length - problems.length} of ${plural(rows.length, 'invoice')} match GSTR-2B. ${problems.length} need a look.` : `All ${plural(rows.length, 'invoice')} match GSTR-2B.`}
                  figures={[{ label: 'Ready to claim', value: money(m.ready.gst), tone: 'success', href: clientPageHref('return-pack', { line: 'ready' }) },
                    ...(isZero(m.held.gst) ? [] : [{ label: 'Held back', value: money(m.held.gst), tone: 'warning', href: clientPageHref('return-pack') }]),
                    ...(isZero(m.portal_only.gst) ? [] : [{ label: 'On the portal, no bill', value: money(m.portal_only.gst), tone: 'danger', href: clientPageHref('missing') }]),
                    ...(isZero(m.later.gst) ? [] : [{ label: 'Comes in a later month', value: money(m.later.gst) }])]}
                  split={TABS.filter(([k]) => k !== 'all').map(([k, label]) => ({ key: k, label, tone: SPLIT_TONE[k], count: rows.filter((r) => r.status === k).length }))} />
      )}
      {focused ? <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-gray-900">Invoice {invoice}</h2>
        <a href={clientPageHref('reconcile', { status: 'all' })} className="text-sm font-semibold text-accent-700 underline">View all invoices</a>
      </div> : <>
        {data?.summary && <Summary lines={data.summary} tab={tab} setTab={setTab} />}
        <Chips value={tab} onPick={setTab} options={[['attention', 'Needs attention', problems.length], ...TABS.map(([k, label]) => [k, label,
          k === 'all' ? rows.length : rows.filter((r) => r.status === k).length, k === 'partly' ? 'Matched, but the invoice number or date is written differently' : undefined])]} />
      </>}
      <DataTable key={caseId ?? invoice ?? 'all'} name="reconciliation" loading={loading} linkedRow={linkedRow} rowKey={rowKey}
                 detail={(r) => <Compare r={r} />}
                 empty={focused ? 'This invoice does not appear in reconciliation for this period.' : rows.length ? <>No invoices with this result. <button type="button" className="font-semibold text-accent-700 underline" onClick={() => setTab('all')}>Show all {rows.length}</button></> : 'No purchase records for this period yet.'}
                 rows={visibleRows} search={!focused && 'Search supplier or invoice'} detailLabel={(r) => (r.status === 'duplicate_in_books' ? ACTION.duplicate_in_books : 'Compare')} columns={[
        col('invoice', 'Invoice', (r) => `${r.supplier} ${r.books?.invoice_no ?? ''} ${r.gstr2b?.invoice_no ?? ''}`, { render: (r) => <Invoice r={r} /> }),
        col('result', 'Result', (r) => NAMES[r.status] ?? r.status, { render: (r) => <span className={`font-semibold ${RESULT_TONE[r.status] ?? 'text-gray-600'}`}>{NAMES[r.status] ?? r.status}</span> }),
        col('gst', 'GST', (r) => (r.books ?? r.gstr2b).tax, { render: (r) => <Gst r={r} /> }),
        col('next', 'Next step', (r) => (r.case_id ? ACTION[r.status] : ''), { render: (r) => (r.case_id && ACTION[r.status]
          ? <a href={caseHref(r.case_id)} className={act}>{ACTION[r.status]}</a> : null) }),
        // every source figure stays in the CSV and the search
        col('supplier', 'Supplier', undefined, { hide: true }),
        side('books', 'invoice_no', 'Books: invoice'), side('books', 'date', 'Books: date'), side('books', 'tax', 'Books: GST'),
        side('gstr2b', 'invoice_no', '2B: invoice'), side('gstr2b', 'date', '2B: date'), side('gstr2b', 'tax', '2B: GST'),
        col('at_risk', 'Held back', (r) => (zero(r.at_risk) ? null : r.at_risk), { hide: true }),
        col('reason', 'Why', undefined, { hide: true })]} />
    </Page>
  );
}
