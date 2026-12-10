import React, { useState } from 'react';
import { QrCode, Camera, CheckCircle2 } from 'lucide-react';
import { caseHref, uploadBill } from '../../api';

const LABEL = {
  supplier_name: 'Supplier', supplier_gstin: 'Supplier GSTIN', invoice_no: 'Invoice no.', invoice_date: 'Date',
  taxable_value: 'Taxable value', rate: 'Rate %', igst: 'IGST', cgst: 'CGST', sgst: 'SGST', total: 'Total',
};

// A bill photo from the shop: the AI reads it, Python checks it, the matcher compares it with GSTR-2B.
export default function BillUpload({ busy, act, onOpen }) {
  const [result, setResult] = useState(null);
  const send = (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    act(async () => {
      setResult(null);
      const r = await uploadBill(file);
      setResult(r);
    });
  };
  const verdict = !result ? null
    : result.case_id ? 'The supplier has not reported this bill: a new case is open.'
    : result.not_chased ? `Not chased: ${result.not_chased}`
    : !result.bill_id ? 'The photo needs a re-snap before it can be matched.'
    : result.rows.length ? 'Read and matched; see below.'
    : result.matched_case ? 'Matches the supplier\'s record on the portal: this is the bill for the case it opens. Nothing for the CA.'
    : 'Matches the supplier\'s record on the portal. Nothing for the CA.';

  return (
    <div className="card p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-semibold text-gray-900">Bill photo from the shop</p>
          <p className="text-xs text-gray-500">The photo goes to the AI to read it (fictional bills only). Unclear fields stay blank.</p>
        </div>
        <label className={`inline-flex shrink-0 whitespace-nowrap items-center gap-1.5 rounded-lg bg-accent-600 px-3 py-2 text-sm font-semibold text-white ${busy ? 'opacity-50' : 'cursor-pointer hover:bg-accent-700'}`}>
          <Camera className="w-4 h-4" />{busy ? 'Working…' : 'Add a bill photo'}
          <input type="file" accept="image/png,image/jpeg,image/webp,application/pdf" className="sr-only" disabled={busy} onChange={send} />
        </label>
      </div>
      {result && (() => {
        const read = Object.keys(LABEL).filter((k) => result.read[k]?.value != null).length;
        const gstin = result.read.supplier_gstin?.value != null && result.bill_id;
        const caseId = result.case_id || result.matched_case;
        return (
          <div role="status" className={`space-y-1.5 rounded-lg border p-3 text-sm ${result.bill_id ? 'border-emerald-200 bg-emerald-50 text-emerald-950' : 'border-amber-300 bg-amber-50 text-amber-950'}`}>
            <p className="flex items-center gap-1.5 font-semibold"><CheckCircle2 aria-hidden="true" className="h-4 w-4" />{verdict}</p>
            <p>{result.bill_id
              ? <>{read} of {Object.keys(LABEL).length} fields read{read < Object.keys(LABEL).length && `, ${Object.keys(LABEL).length - read} unclear (left blank)`}.
                {' '}{gstin ? 'The supplier GSTIN passed its check-digit test.' : 'The supplier GSTIN is unclear.'}</>
              : 'A check on what was read failed (the sums or the GSTIN), so no bill was made and nothing was guessed.'}</p>
            <p className="flex flex-wrap gap-x-4 gap-y-1 font-semibold">
              {result.bill_id && <a className="text-accent-700 underline" href={`#bill/${encodeURIComponent(result.bill_id)}`}>Review the bill</a>}
              {caseId && <a className="text-accent-700 underline" href={caseHref(caseId)} onClick={() => onOpen(caseId)}>Open the case</a>}
              <button type="button" className="min-h-8 text-accent-700 underline" onClick={() => setResult(null)}>Add another photo</button>
            </p>
          </div>
        );
      })()}
      {result && (
        <div className="space-y-2 text-sm">
          {result.einvoice && result.einvoice.differs.length === 0 && (
            <p className="flex items-start gap-1.5 text-xs text-emerald-800">
              <QrCode aria-hidden="true" className="mt-0.5 w-3.5 h-3.5 shrink-0" />
              <span>E-invoice QR read without AI: {result.einvoice.confirmed.length} fields agree
                {result.einvoice.filled.length > 0 && `, ${result.einvoice.filled.length} filled in from the QR`}.
                Its signature isn't checked here: verify the IRN on the e-invoice portal before relying on it.</span>
            </p>
          )}
          <dl className="grid grid-cols-1 min-[1100px]:grid-cols-2 gap-x-6 gap-y-1 text-xs">
            {Object.entries(LABEL).map(([k, label]) => (
              <div key={k} className="flex justify-between gap-2 border-b border-gray-100 py-0.5">
                <dt className="text-gray-500">{label}</dt>
                <dd className="text-right text-gray-900 break-all">
                  {result.read[k]?.value ?? <span className="text-amber-700">unclear</span>}
                  {result.read[k]?.value != null && <span className="ml-1 text-gray-400">{Math.round(result.read[k].confidence * 100)}%</span>}
                </dd>
              </div>
            ))}
          </dl>
          {result.rows.map((q, i) => (
            <div key={i} className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs space-y-1">
              <p className="font-semibold text-amber-900">{q.issue}</p>
              <p className="text-gray-700">{q.reason}</p>
              <p className="text-gray-500">Rule {q.rule}{q.citations.length > 0 && `: ${q.citations[0]}`}</p>
              <p className="text-gray-700"><b>Next:</b> {q.recommended_action}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
