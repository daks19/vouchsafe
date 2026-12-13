import React, { useEffect, useState } from 'react';
import { getReadback } from '../../api';
import DataTable from '../../components/ui/DataTable';
import { htmlLang } from '../../status';
import Headline from '../../components/ui/Headline';
import MoneyFlow from '../../components/pictures/MoneyFlow';
import { Page, amount, caseLink, col, date, isZero, money, monthOf, orDash, useData } from '../shared';

export function ReturnPack() {
  const { data, error, failed, loading, load } = useData('/api/reconcile');
  const { data: m } = useData('/api/money');
  const [back, setBack] = useState(null);
  const [shown, setShown] = useState(null);  // the kind of line whose bills are listed
  useEffect(() => { getReadback().then(setBack).catch(() => setBack(null)); }, []);
  const itc = data?.itc ?? [];
  const line = itc.find((l) => l.kind === shown);
  const bills = col('bills', 'Bills', undefined, { right: true, render: (r) => (
    <button type="button" aria-expanded={shown === r.kind} onClick={() => setShown(shown === r.kind ? null : r.kind)}
            className="font-semibold text-accent-700 underline">{r.bills} {shown === r.kind ? '(hide)' : '(see them)'}</button>) });
  return (
    <Page title="Return pack" sub="The input-credit figures for GSTR-3B, prepared for the CA. Nothing is filed." error={error} failed={failed} retry={load}>
      {data && m && (() => { const ready = itc.find((l) => l.kind === 'ready'); return (
        <Headline eyebrow={`${monthOf(data.period)} · GSTR-3B Table 4, draft for CA review`}
                  lead={ready?.bills ? `${money(m.ready.gst)} of GST on ${ready.bills} bill${ready.bills === 1 ? '' : 's'} is ready for your CA to claim.` : 'No bill is ready to claim yet.'}
                  figures={[{ label: 'Ready to claim', value: money(m.ready.gst), tone: 'success' },
                    ...(isZero(m.held.gst) ? [] : [{ label: 'Held back', value: money(m.held.gst), tone: 'warning' }]),
                    ...(isZero(m.later.gst) ? [] : [{ label: 'Comes in a later month', value: money(m.later.gst) }])]} />
      ); })()}
      {m?.cash_line && <p className="text-sm text-gray-800">{m.cash_line}</p>}
      {data && <MoneyFlow itc={itc} month={monthOf(data.period)} />}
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
