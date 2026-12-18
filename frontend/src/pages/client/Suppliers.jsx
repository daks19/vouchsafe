import React, { useState } from 'react';
import { caseHref, post } from '../../api';
import DataTable from '../../components/ui/DataTable';
import { useHash } from '../work/Today';
import { safeDecode, splitHash } from '../../route';
import StatTile from '../../components/ui/StatTile';
import { STATUS, WORKFLOW } from '../../status';
import Headline from '../../components/ui/Headline';
import { Chips, Page, TABS, amount, btn, caseLink, col, date, dmy, isZero, money, plural, useData, when } from '../shared';

export function Suppliers() {
  const hash = useHash();
  const open = splitHash(hash).path.match(/^supplier\/(.+)$/)?.[1];
  return open ? <Supplier key={hash} name={safeDecode(open) ?? open} /> : <VendorChase />;
}

const supplierHref = (name) => `#supplier/${encodeURIComponent(name)}`;
const AGES = [['0-30', '0–30 days'], ['31-60', '31–60 days'], ['61+', '61+ days']];
// said once: how many bills, and the credit they hold up
const risk = (r) => (Number(r.at_risk) ? `${plural(Number(r.problems), 'bill')} · ${money(r.at_risk)} at risk`
  : Number(r.problems) ? `${plural(Number(r.problems), 'bill')} to check` : `${plural(r.bills, 'bill')}, nothing wrong`);
const contact = (r) => {
  const e = r.history?.filter((x) => x.kind !== 'portal.checked').at(-1);
  return e ? `${e.kind === 'supplier.replied' ? 'Replied' : 'Messaged'} ${when(e.at)}` : 'Not contacted yet';
};

function VendorChase() {
  const { data, error, failed, loading, load } = useData('/api/suppliers');
  const [all, setAll] = useState(false);
  const [checked, setChecked] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const runCheck = async () => {
    setBusy(true); setErr(null);
    try { setChecked(await post('/api/suppliers/check')); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  const rows = data?.suppliers ?? [];
  const flagged = rows.filter((r) => Number(r.problems));
  return (
    <Page title="Vendor chase list" sub="GST differences in reconciliation and the supplier follow-up history. The totals include differences on closed cases." error={error} failed={failed} retry={load}
          actions={<button type="button" disabled={busy} className={btn} onClick={runCheck}>{busy ? 'Checking…' : 'Check every supplier GSTIN'}</button>}>
      {err && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{err}</p>}
      {checked && (
        <section aria-labelledby="gstin-check" className="space-y-2">
          <h2 id="gstin-check" className="font-bold text-gray-900">GSTIN check (registration status is simulated)</h2>
          <table className="text-sm"><thead><tr className="text-left text-gray-700"><th className="pr-4">Supplier</th><th className="pr-4">GSTIN</th><th className="pr-4">Check digit</th><th className="pr-4">Registration</th><th>Last GSTR-1 filed</th></tr></thead>
            <tbody>{checked.rows.map((r) => (
              <tr key={r.gstin} className="border-t border-gray-200"><td className="pr-4">{r.supplier}</td><td className="pr-4 tabular-nums">{r.gstin}{r.read_as && <span className="block text-xs text-gray-600">Read from a bill as {r.read_as}</span>}</td>
                <td className={`pr-4 ${r.valid ? '' : 'font-semibold text-red-700'}`}>{r.valid ? 'Valid' : 'Wrong: ask the supplier'}</td>
                <td className={`pr-4 ${r.registration === 'Cancelled' ? 'font-semibold text-red-700' : ''}`}>{r.registration ? (r.registration === 'Cancelled' ? `Cancelled from ${dmy(r.since)}` : r.registration) : 'Not looked up'}</td>
                <td>{r.filed_gstr1_on ? dmy(r.filed_gstr1_on) : 'Not in GSTR-2B'}</td></tr>))}</tbody></table>
        </section>
      )}
      {data?.totals && (() => { const t = data.totals; return (
        <Headline eyebrow="GST differences by invoice age"
                  lead={t.with_problems ? `${t.with_problems} of ${plural(t.suppliers, 'supplier')} ${t.with_problems === 1 ? 'has' : 'have'} a bill that does not match GSTR-2B.` : `All ${plural(t.suppliers, 'supplier')} match GSTR-2B this month.`}
                  figures={[{ label: 'GST differences', value: money(t.at_risk), tone: isZero(t.at_risk) ? undefined : 'warning' },
                    ...AGES.map(([k, label]) => ({ label, value: isZero(t.by_age[k]) ? '–' : money(t.by_age[k]), tone: k === '61+' && !isZero(t.by_age[k]) ? 'danger' : undefined }))]} />
      ); })()}
      {flagged.length > 0 && <Chips value={all ? 'all' : 'problem'} onPick={(k) => setAll(k === 'all')} options={[['problem', 'With a problem', flagged.length], ['all', 'All suppliers', rows.length]]} />}
      <DataTable name="suppliers" loading={loading} rows={all ? rows : flagged} empty="No supplier has a problem bill this month." emptyAction={{ label: 'See Reconciliation', href: '#reconcile' }} onOpen={(r) => { window.location.hash = supplierHref(r.supplier); }} openLabel={(r) => (Number(r.problems) ? 'Review follow-ups' : 'See bills')} columns={[
        col('supplier', 'Supplier', undefined, { render: (r) => <a className="font-semibold text-accent-700 underline" href={supplierHref(r.supplier)}>{r.supplier}</a> }),
        col('at_risk', 'GST difference', (r) => Number(r.at_risk), { render: (r) => <span className="tabular-nums">{risk(r)}</span> }),
        col('status', 'Filing'), col('contact', 'Last contact', contact),
        // the counts and the ageing stay in the CSV; each bill's age is on the supplier's page
        col('bills', 'Bills', undefined, { hide: true }), col('problems', 'With a problem', undefined, { hide: true }),
        ...AGES.map(([k, label]) => col(`age-${k}`, label, (r) => Number(r.by_age[k].gst), { hide: true }))]} />
    </Page>
  );
}

// One supplier: their bills, how many GSTR-2B shows, their open cases with the GST at stake, every message.
function Supplier({ name }) {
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
          {data.filing && (
            <section aria-labelledby="sup-filing" className="space-y-1">
              <h2 id="sup-filing" className="font-bold text-gray-900">Filing record</h2>
              {data.filing.filed.length ? data.filing.filed.map((f) => (
                <p key={f.period} className="text-sm text-gray-700">Sales return (GSTR-1) for {f.period} filed on {dmy(f.on)}.</p>
              )) : <p className="text-sm text-gray-700">No GSTR-1 filing date for this supplier in GSTR-2B.</p>}
              {data.filing.registration && <p className="text-sm text-gray-700">Registration: {data.filing.registration === 'Cancelled' ? `Cancelled from ${dmy(data.filing.since)}` : data.filing.registration} (simulated portal check)</p>}
            </section>
          )}
          {Number(data.hold) > 0 && (
            <p className="rounded-lg border border-accent-600 bg-accent-100 p-4 text-sm text-gray-900">
              Paying {name} before they fix this? You may keep back the GST on these bills, <strong className="tabular-nums">{money(data.hold)}</strong>, until they show in GSTR-2B. This is advice only: Vouchsafe moves no money.
            </p>
          )}
          {data.problems.length > 0 && (
            <section aria-labelledby="sup-problems" className="space-y-2">
              <h2 id="sup-problems" className="font-bold text-gray-900">Bills with a problem</h2>
              <DataTable name="supplier-problems" rows={data.problems} columns={[col('invoice_no', 'Invoice'),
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
