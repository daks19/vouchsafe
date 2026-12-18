import DataTable from '../../components/ui/DataTable';
import RcmRent from '../../components/bills/RcmRent';
import PlainGstr3b from '../../components/pictures/PlainGstr3b';
import { clientPageHref } from '../../api';
import { Page, amount, btn, col, date, orDash, useData } from '../shared';

export function Gstr3b() {
  const { data, error, failed, loading, load } = useData('/api/gstr3b');
  const a5 = data?.table4.find((r) => r.code === '4(A)(5)');
  return (
    <Page title="GSTR-3B draft" sub="Review the populated tables and the figures the CA needs to enter." error={error} failed={failed} retry={load}
          actions={<a href={clientPageHref('return-pack')} className={`${btn} no-print inline-flex min-h-10 items-center`}>Back to return pack</a>}>
      {data && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{data.simulated} Period {data.period.slice(0, 2)}-{data.period.slice(2)}.</p>}
      <section aria-labelledby="t4" className="space-y-2">
        <h2 id="t4" className="font-bold text-gray-900">Table 4: Eligible ITC</h2>
        {data && <PlainGstr3b table4={data.table4} />}
        <DataTable name="gstr3b-table4" loading={loading} rows={data?.table4 ?? []} rowKey={(r) => r.code} columns={[
          col('code', 'Table', undefined, { render: (r) => <span className="whitespace-nowrap font-semibold">{r.code}</span> }), col('label', 'Details'),
          orDash('igst', 'IGST'), orDash('cgst', 'CGST'), orDash('sgst', 'SGST'), orDash('cess', 'Cess'),
          col('source', 'Where it comes from', (r) => [r.source, r.note].filter(Boolean).join(' '), { render: (r) => <span className="text-gray-700">
            {r.code === '4(A)(5)' ? <a className="font-semibold text-accent-700 underline" href={clientPageHref('return-pack', { line: 'ready' })}>{r.source}</a> : r.source}
            {r.note && <span className="block text-xs">{r.note}</span>}</span> })]} />
        <p className="text-xs text-gray-700">A line with "No data in Vouchsafe" (imports, reverse charge, ISD, reclaims) is entered by the CA on the portal if it applies to this client.</p>
        {a5?.bills?.length > 0 && (
          <details className="card p-4"><summary className="min-h-8 cursor-pointer font-semibold text-gray-900">The {a5.bills.length} bills in 4(A)(5)</summary>
            <div className="mt-3"><DataTable name="gstr3b-4a5-bills" rows={a5.bills} columns={[col('supplier', 'Supplier'), col('invoice_no', 'Invoice'), date('date', 'Date'), amount('book_gst', 'GST')]} /></div>
          </details>)}
      </section>
      {data?.not_in_4a.length > 0 && (
        <section aria-labelledby="not4a" className="space-y-2">
          <h2 id="not4a" className="font-bold text-gray-900">Not in 4(A)(5), and why</h2>
          <DataTable name="gstr3b-not-in-4a" rows={data.not_in_4a} columns={[col('line', 'Line', undefined, { render: (r) => <a className="font-semibold text-accent-700 underline" href={clientPageHref('return-pack')}>{r.line}</a> }),
            col('bills', 'Bills', undefined, { right: true }), amount('gst', 'GST'), col('why', 'Why')]} />
        </section>)}
      {data && (
        <section aria-labelledby="others" className="space-y-2">
          <h2 id="others" className="font-bold text-gray-900">Other tables</h2>
          <ul className="grid gap-2 sm:grid-cols-2">{data.other.map((t) => (
            <li key={t.table} className="card p-3 text-sm"><p className="font-semibold text-gray-900">{t.table} · {t.title}</p><p className="text-gray-700">Needs: {t.needs}</p></li>))}
          </ul>
        </section>)}
      <RcmRent />
    </Page>
  );
}

// The return pack: the GSTR-3B input-credit figure, then every bill not in it and why (gstagent/credit.py names them).
