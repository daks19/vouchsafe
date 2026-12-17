import React, { useEffect, useRef, useState } from 'react';
import { clientPageHref, getReadback, route } from '../../api';
import DataTable from '../../components/ui/DataTable';
import { htmlLang } from '../../status';
import ReadAloud from '../../components/ui/ReadAloud';
import Headline from '../../components/ui/Headline';
import MoneyFlow from '../../components/pictures/MoneyFlow';
import { NextLink, Page, amount, caseLink, col, date, isZero, money, monthOf, orDash, useData } from '../shared';
import { splitHash } from '../../route';
import { useHash } from '../work/Today';

export function ReturnPack() {
  const { data, error, failed, loading, load } = useData('/api/reconcile');
  const { data: tally, error: tallyError } = useData('/api/tally');
  const { data: m } = useData('/api/money');
  const [back, setBack] = useState(null);
  const hash = useHash();
  const shown = splitHash(hash).params.get('line');
  const breakdown = useRef(null);
  useEffect(() => { getReadback().then(setBack).catch(() => setBack(null)); }, []);
  const itc = data?.itc ?? [];
  const line = itc.find((l) => l.kind === shown);
  const tallyButton = "inline-flex min-h-10 items-center rounded-lg border border-gray-300 bg-white px-3 font-semibold text-accent-800";
  useEffect(() => {
    if (!line) return;
    breakdown.current?.scrollIntoView({ block: 'nearest' });
    breakdown.current?.focus({ preventScroll: true });
  }, [line]);
  const bills = col('bills', 'Bills', undefined, { right: true, render: (r) => (
    <button type="button" aria-expanded={shown === r.kind} onClick={() => { window.location.hash = clientPageHref('return-pack', shown === r.kind ? {} : { line: r.kind }); }}
            className="font-semibold text-accent-700 underline">{r.bills} {shown === r.kind ? '(hide)' : '(see them)'}</button>) });
  return (
    <Page title="Return pack" sub="Review the bills and input credit that feed GSTR-3B." error={error} failed={failed} retry={load}
          actions={<>
            <NextLink href={clientPageHref('gstr3b')}>Open GSTR-3B draft</NextLink>
            {tally?.vouchers > 0 ? <a href={route('/api/tally.xml')} download className={tallyButton}>Download Tally file</a>
              : <button type="button" disabled className={`${tallyButton} opacity-50`}>Download Tally file</button>}
          </>}>
      <section aria-label="Tally import" className="text-sm text-gray-700">
        {tallyError ? <p role="alert">Could not load the Tally export: {tallyError}</p> : tally ? <>
          <p>Review the bills first. In Tally Prime, use Alt+O (Import), then Transactions. Import into Tally has yet to be verified. Vouchsafe posts nothing.</p>
          <p>{tally.vouchers} {tally.vouchers === 1 ? 'bill' : 'bills'} ready to export{tally.skipped.length ? ` · ${tally.skipped.length} skipped` : ''}.</p>
          {tally.skipped.length > 0 && <ul className="mt-1 list-disc pl-5">{tally.skipped.map((bill) => <li key={bill.bill_id}>{bill.bill_id} · {bill.reason}</li>)}</ul>}
        </> : <p role="status">Checking bills for Tally export…</p>}
      </section>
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
          invoices with no bill, on the cases still open. <a href={clientPageHref('cases', { show: 'open' })} className="font-semibold text-accent-700 underline">Review open cases</a></p>
      </section>
      {line && (
        <section className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 ref={breakdown} tabIndex={-1} className="font-bold text-gray-900">{line.line} · {line.bills} bills</h2>
            <a className="text-sm font-semibold text-accent-700 underline" href={clientPageHref('return-pack')}>Close bill list</a>
          </div>
          <DataTable name="return-pack-bills" rows={line.list} empty="No bills on this line." columns={[col('supplier', 'Supplier'),
            col('invoice_no', 'Invoice'), date('date', 'Date'), orDash('book_gst', 'Book GST'), orDash('gstr2b_gst', 'GSTR-2B GST'),
            orDash('held', 'Held back'), col('case_id', 'Case', (r) => r.case_id ?? '', { render: caseLink })]} />
        </section>
      )}
      {back && (
        <section className="card p-4">
          <h2 className="mb-2 font-bold text-gray-900">In the owner's words</h2>
          <p lang={htmlLang(back.lang)} className="whitespace-pre-line text-sm text-gray-900 mb-3">{back.text}</p>
          <ReadAloud key={back.sha256} text={back.text} lang={back.lang} voiceId={back.voice_id} label="Listen to return read-back" />
        </section>
      )}
    </Page>
  );
}
