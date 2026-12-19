import React, { useEffect, useState } from 'react';
import { ArrowLeftRight, Camera, ListChecks, ScanText } from 'lucide-react';
import { caseHref, clientOnScreen, clientPageHref, getClients, route, uploadBill } from '../../api';
import BillUpload from '../../components/bills/BillUpload';
import DataTable from '../../components/ui/DataTable';
import { useHash } from '../work/Today';
import { safeDecode } from '../../route';
import Badge from '../../components/ui/Badge';
import { CHECK_RESULT, NextLink, Page, TABS, amount, btn, caseLink, col, date, dmy, money, useData } from '../shared';

const FIELD = { supplier_name: 'Supplier', supplier_gstin: 'Supplier GSTIN', buyer_gstin: 'Buyer GSTIN', doc_type: 'Document type',
  invoice_no: 'Invoice number', invoice_date: 'Invoice date', invoice_date_printed: 'Date as printed', place_of_supply: 'Place of supply (state code)',
  hsn: 'HSN codes', taxable_value: 'Taxable value', rate: 'GST rate (%)', igst: 'IGST', cgst: 'CGST', sgst: 'SGST', total: 'Grand total',
  rates: 'All rates on the bill (%)', other_charges: 'Other charges', item_lines: 'Item rows (qty × price = amount)',
  amount_in_words: 'Amount in words' };

// "120|62.50|7500.00;40|175|7000" as the reader returns it, one printed row per line
const itemRows = (v) => v.split(';').map((r) => r.split('|')).map((c) => (c.length === 3 ? `${c[0]} × ${c[1]} = ${c[2]}` : c.join(' '))).join('\n');

// One bill: the photo beside what was read from it, the GSTIN check, the failed checks and the GSTR-2B match.
function BillReview({ id }) {
  const { data, error, failed, load } = useData(`/api/bills/${encodeURIComponent(id)}`);
  const photo = route(`/api/bills/${encodeURIComponent(id)}/photo`);
  const g = data?.gstin;
  const invoice = data?.fields.find((field) => field.key === 'invoice_no' && !field.unclear)?.value;
  const names = Object.fromEntries(TABS);
  return (
    <Page title={`Bill ${id}`} sub="The photo beside what was read from it. Unclear fields stay blank: ask the shop for a clearer photo." error={error} failed={failed} retry={load}
          actions={<>
            <a className={`${btn} inline-flex items-center`} href={clientPageHref('bills')}>Back to bill inbox</a>
            {data?.case_id ? <NextLink href={caseHref(data.case_id)}>Open case</NextLink>
              : data?.match && invoice && <NextLink href={clientPageHref('reconcile', { row: invoice, focus: 'invoice' })}>Compare in reconciliation</NextLink>}
          </>}>
      {data && (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <figure className="card p-2 2xl:sticky 2xl:top-2">
            {!data.photo ? <p className="p-4 text-sm text-gray-700">The photo is no longer kept: the demo keeps only the latest photos.</p>
              : data.media_type === 'application/pdf'
              ? <a className="font-semibold text-accent-700 underline" href={photo} target="_blank" rel="noreferrer">Open the bill (PDF)</a>
              : <img src={photo} alt={`Bill ${id} as the shop sent it`} className="w-full rounded-lg" />}
            <figcaption className="px-1 pt-1 text-xs text-gray-600">Sent {dmy(data.at)}</figcaption>
          </figure>
          <div className="space-y-4">
            <section className={`rounded-lg p-3 text-sm ${data.case_id || !data.read ? 'bg-amber-50 text-amber-900' : 'bg-emerald-50 text-emerald-800'}`} aria-label="What came of it">
              <p className="font-semibold">{data.outcome}</p>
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
            <section className="card space-y-4 p-4" aria-labelledby="checklist">
              <h2 id="checklist" className="font-bold text-gray-900">Checks on this bill</h2>
              {data.checklist?.length > 0 && (
                <ul className="space-y-1.5 text-sm">
                  {data.checklist.map((c) => { const [tone, word] = CHECK_RESULT[c.result];
                    return <li key={c.check} className="flex items-baseline gap-2"><Badge variant={tone} size="xs">{word}</Badge>
                      <span><b className="text-gray-900">{c.label}.</b> {c.result !== 'pass' && <span className="text-gray-800">{c.why}</span>}
                        {c.rule && <span className="text-xs text-gray-600"> ({c.rule})</span>}</span></li>; })}
                </ul>
              )}
              <div className="border-t border-gray-200 pt-3">
                <h3 className="mb-1 text-sm font-bold text-gray-900">GSTIN</h3>
                {!g ? <p className="text-sm text-gray-700">No supplier GSTIN could be read.</p>
                  : <p className={`text-sm ${g.valid ? 'text-emerald-800' : 'text-red-800'}`}>
                      <span className="font-mono">{g.gstin}</span>: {g.valid ? `valid (checksum agrees${g.state_code ? `, state code ${g.state_code}` : ''})` : `not valid: ${g.reason}`}{g.repaired && ' (one character repaired: confirm with the supplier)'}
                    </p>}
              </div>
              <div className="border-t border-gray-200 pt-3">
                <h3 className="mb-1 text-sm font-bold text-gray-900">Against GSTR-2B</h3>
                {!data.match ? <p className="text-sm text-gray-700">Not matched: the bill could not be read well enough to check.</p> : (
                  <>
                    <p className="text-sm text-gray-900"><strong>{names[data.match.status] ?? data.match.status}.</strong> {data.match.reason}</p>
                    {data.gstr2b && (
                      <p className="mt-1 text-sm text-gray-700">In GSTR-2B: {data.gstr2b.supplier}, invoice {data.gstr2b.invoice_no} of {dmy(data.gstr2b.date)},
                        taxable {money(data.gstr2b.taxable)}, GST {money(data.gstr2b.tax)}.</p>
                    )}
                  </>
                )}
              </div>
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

// What happens to a bill photo. Each step is something the code really does.
const STEPS = [
  [Camera, 'The shop sends a photo', 'Or you add one here. A WhatsApp-style photo is enough.'],
  [ScanText, 'Each field is read', 'A field that cannot be read stays blank. It never guesses.'],
  [ListChecks, 'Code checks the bill', 'GSTIN checksum, the tax split, rows × price, the amount in words, the rate for its HSN code.'],
  [ArrowLeftRight, 'Matched to GSTR-2B', 'A bill the supplier has not reported becomes a case, with the message drafted for approval.'],
];

// folded away: there for a first visit, out of the way of the work
function HowItWorks() {
  return (
    <details className="card p-0">
      <summary className="flex min-h-11 cursor-pointer items-center px-4 font-bold text-gray-900">How bill reading works</summary>
      <ol className="grid gap-4 p-4 pt-1 sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map(([Icon, title, body], i) => (
          <li key={title} className="relative rounded-xl border border-gray-200 bg-gray-50/70 p-4">
            <span className="absolute right-3 top-2 font-display text-3xl font-bold text-gray-200" aria-hidden="true">{i + 1}</span>
            <Icon aria-hidden="true" className="h-6 w-6 text-accent-700" />
            <h3 className="mt-2 font-bold text-gray-900">{title}</h3>
            <p className="mt-1 text-sm text-gray-700">{body}</p>
          </li>
        ))}
      </ol>
    </details>
  );
}

function BillInbox() {
  const { data, error, failed, setError, load, loading } = useData('/api/bills');
  const [busy, setBusy] = useState(false);
  const act = async (fn) => {
    setBusy(true);
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); load(); }
  };
  const read = async (name) => {
    const r = await fetch(route(`/api/bills/samples/${name}`));
    if (!r.ok) throw new Error('The sample bill could not be loaded. Try again or add a bill photo.');
    await uploadBill(new File([await r.blob()], `${name}.png`, { type: 'image/png' }), { recordedSample: true });
  };
  const sample = (name) => act(() => read(name));
  const reviewed = data?.bills.find((b) => b.photo_id);
  const [elsewhere, setElsewhere] = useState(null);  // the demo client whose sample photos are made out to it
  useEffect(() => { getClients().then((cs) => setElsewhere(cs.find((c) => c.kind === 'sample' && String(c.id) !== String(clientOnScreen())) ?? null)).catch(() => {}); }, []);
  return (
    <Page title="Bill inbox" sub="Add bills and review the fields, checks, and match results." error={error} failed={failed} retry={load}
          actions={<NextLink href={clientPageHref('reconcile')}>Open reconciliation</NextLink>}>
      <BillUpload busy={busy} act={act} onOpen={() => {}} />
      {busy && <p role="status" className="text-sm font-semibold text-gray-700">Reading the bill and checking the fields…</p>}
      {data?.samples?.length > 0 && (
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Try a sample bill">
          <span className="text-sm text-gray-700">Add a fictional bill using its recorded AI read. Vouchsafe checks and matches the fields now.</span>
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
      {data && !data.bills.length && !data.samples?.length && elsewhere && (
        <p className="flex flex-wrap items-center gap-3 text-sm text-gray-800">
          <span>This client has no sample photos. {elsewhere.name} has some, read and checked offline:</span>
          <a href={`#bills?client=${elsewhere.id}`} className="inline-flex min-h-10 items-center rounded-lg bg-accent-600 px-4 font-semibold text-white hover:bg-accent-700">Try a sample bill on {elsewhere.name}</a>
        </p>
      )}
      {(!data || data.bills.length > 0) && <DataTable name="bill-inbox" loading={loading} rows={data?.bills ?? []} empty="No bill photos yet. Add a photo or try a sample above."
                 columns={[col('outcome', 'What came of it', undefined, { render: (r) => <span>{r.outcome}
                   {r.filename && <span className="block text-xs text-gray-600">File: {r.filename}</span>}
                   {!r.bill_id && <span className="block text-xs text-gray-700">Send a clearer photo with <b>Add a bill photo</b> above.</span>}</span> }), col('supplier', 'Supplier', (r) => r.supplier ?? ''), col('invoice_no', 'Invoice', (r) => r.invoice_no ?? ''),
                   date('date', 'Date'), amount('tax', 'GST'), col('case_id', 'Case', (r) => r.case_id ?? '', { render: caseLink }),
                   col('photo_id', 'Bill', (r) => r.photo_id ?? '', { render: (r) => r.photo_id && <a className="font-semibold text-accent-700 underline" href={`#bill/${encodeURIComponent(r.photo_id)}`}>Review</a> })]} />}
      <HowItWorks />
    </Page>
  );
}
