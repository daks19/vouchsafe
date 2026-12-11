import React, { useState } from 'react';
import { caseHref } from '../../api';
import DataTable from '../../components/ui/DataTable';
import { useHash } from '../work/Today';
import { safeDecode, splitHash } from '../../route';
import StatTile from '../../components/ui/StatTile';
import { STATUS, WORKFLOW } from '../../status';
import Headline from '../../components/ui/Headline';
import { Chips, Page, TABS, amount, btn, caseLink, col, date, isZero, money, plural, useData, when } from '../shared';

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
  const { data, error, failed, loading, load } = useData('/api/suppliers');
  const [all, setAll] = useState(false);
  const rows = data?.suppliers ?? [];
  const flagged = rows.filter((r) => Number(r.problems));
  return (
    <Page title="Vendor chase list" sub="Credit at risk per supplier and every message sent. A late filing is not a sign of fraud." error={error} failed={failed} retry={load}>
      {data?.totals && (() => { const t = data.totals; return (
        <Headline eyebrow="Credit at risk, by how old the bill is"
                  lead={t.with_problems ? `${t.with_problems} of ${plural(t.suppliers, 'supplier')} ${t.with_problems === 1 ? 'has' : 'have'} a bill that does not match GSTR-2B.` : `All ${plural(t.suppliers, 'supplier')} match GSTR-2B this month.`}
                  figures={[{ label: 'Credit at risk', value: money(t.at_risk), tone: isZero(t.at_risk) ? undefined : 'warning' },
                    ...AGES.map(([k, label]) => ({ label, value: isZero(t.by_age[k]) ? '–' : money(t.by_age[k]), tone: k === '61+' && !isZero(t.by_age[k]) ? 'danger' : undefined }))]} />
      ); })()}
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
  const { data, error, failed, load } = useData(`/api/suppliers/${encodeURIComponent(name)}`);
  const names = Object.fromEntries(TABS);
  return (
    <Page title={name} sub="Their bills this month, what GSTR-2B shows, their cases and every message. A late filing is not a sign of fraud." error={error} failed={failed} retry={load}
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
