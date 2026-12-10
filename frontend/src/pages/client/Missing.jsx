import DataTable from '../../components/ui/DataTable';
import { Page, TODO, WHO, caseLink, col, orDash, useData } from '../shared';

export function Missing() {
  const { data, error, loading, load } = useData('/api/reconcile');
  const rows = (data?.rows ?? []).filter((r) => TODO[r.status]);
  return (
    <Page title="Still missing this month" sub="What is left before the books and GSTR-2B agree." error={error} retry={load}>
      <DataTable name="still-missing" loading={loading} rows={rows} rowKey={(r) => (r.books ?? r.gstr2b).invoice_no} empty="Every bill in the books is in GSTR-2B." emptyAction={{ label: 'See Reconciliation', href: '#reconcile' }} columns={[col('todo', 'To do', (r) => TODO[r.status]), col('who', 'Who acts', (r) => WHO[r.status][1], { render: (r) => { const [Icon, who] = WHO[r.status]; return <span className="inline-flex items-center gap-1"><Icon aria-hidden="true" className="h-4 w-4" />{who}</span>; } }), col('supplier', 'Supplier'),
        col('invoice', 'Invoice', (r) => (r.books ?? r.gstr2b).invoice_no, { render: (r) => { const n = (r.books ?? r.gstr2b).invoice_no; return r.status === 'duplicate_in_books' ? <a className="font-semibold text-accent-700 underline" href={`#reconcile?row=${n}`}>{n}</a> : n; } }), orDash('book_gst', 'Book GST', (r) => r.books?.tax), orDash('gstr2b_gst', 'GSTR-2B GST', (r) => r.gstr2b?.tax),
        orDash('held', 'Held back', (r) => (/^0(\.0+)?$/.test(r.at_risk) ? null : r.at_risk)), col('case', 'Case', (r) => r.case_id ?? '', { render: caseLink })]} />
    </Page>
  );
}


// GSTR-3B draft: Table 4 from the Return pack figures (gstagent/gstr3b.py); every other table says what it needs.
