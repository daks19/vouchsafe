import React, { useState } from 'react';
import { caseHref, route, uploadBill } from '../../api';
import BillUpload from '../../components/bills/BillUpload';
import DataTable from '../../components/ui/DataTable';
import { useHash } from '../work/Today';
import { safeDecode } from '../../route';
import Badge from '../../components/ui/Badge';
import { CHECK_RESULT, Page, TABS, amount, btn, caseLink, col, date, dmy, money, useData } from '../shared';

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
