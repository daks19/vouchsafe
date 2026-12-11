import DataTable from '../../components/ui/DataTable';
import Headline from '../../components/ui/Headline';
import { caseHref } from '../../api';
import { Page, TODO, WHO, col, isZero, money, monthOf, orDash, plural, useData } from '../shared';

export function Missing() {
  const { data, error, failed, loading, load } = useData('/api/reconcile');
  const { data: m } = useData('/api/money');
  const rows = (data?.rows ?? []).filter((r) => TODO[r.status]);
  const by = (who) => rows.filter((r) => WHO[r.status][1] === who).length;
  return (
    <Page title="Still missing this month" sub="What is left before the books and GSTR-2B agree." error={error} failed={failed} retry={load}>
      {data && m && (
        <Headline eyebrow={`${monthOf(data.period)} · before the books and GSTR-2B agree`}
                  lead={rows.length ? `${plural(rows.length, 'thing')} left: ${[['Shop', 'on the shop'], ['Supplier', 'on suppliers'], ['CA', 'on you']].filter(([w]) => by(w)).map(([w, words]) => `${by(w)} ${words}`).join(', ')}.` : 'Nothing left: the books and GSTR-2B agree.'}
                  figures={[...(isZero(m.portal_only.gst) ? [] : [{ label: 'On the portal, no bill', value: money(m.portal_only.gst), tone: 'danger' }]),
                    ...(isZero(m.held.gst) ? [] : [{ label: 'Held back', value: money(m.held.gst), tone: 'warning', href: '#return-pack' }])]}
                  split={[['Shop', 'info'], ['Supplier', 'warning'], ['CA', 'neutral']].map(([w, tone]) => ({ key: w, tone, label: `On the ${w === 'CA' ? 'CA' : w.toLowerCase()}`, count: by(w) }))} />
      )}
      <DataTable name="still-missing" loading={loading} rows={rows} rowKey={(r) => (r.books ?? r.gstr2b).invoice_no} empty="Every bill in the books is in GSTR-2B." emptyAction={{ label: 'See Reconciliation', href: '#reconcile' }} columns={[
        // the task is the link: to its case, or for a double entry to the two entries side by side
        col('todo', 'To do', (r) => TODO[r.status], { render: (r) => { const to = r.status === 'duplicate_in_books' ? `#reconcile?status=all&q=${encodeURIComponent(r.books.invoice_no)}` : r.case_id && caseHref(r.case_id);
          return to ? <a className="font-semibold text-accent-700 underline" href={to}>{TODO[r.status]}</a> : TODO[r.status]; } }),
        col('who', 'Who acts', (r) => WHO[r.status][1], { render: (r) => { const [Icon, who] = WHO[r.status]; return <span className="inline-flex items-center gap-1"><Icon aria-hidden="true" className="h-4 w-4" />{who}</span>; } }), col('supplier', 'Supplier'),
        col('invoice', 'Invoice', (r) => (r.books ?? r.gstr2b).invoice_no), orDash('book_gst', 'Book GST', (r) => r.books?.tax), orDash('gstr2b_gst', 'GSTR-2B GST', (r) => r.gstr2b?.tax),
        orDash('held', 'Held back', (r) => (/^0(\.0+)?$/.test(r.at_risk) ? null : r.at_risk)), col('case', 'Case', (r) => r.case_id ?? '', { hide: true })]} />
    </Page>
  );
}


// GSTR-3B draft: Table 4 from the Return pack figures (gstagent/gstr3b.py); every other table says what it needs.
