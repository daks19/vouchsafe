import { route } from '../../api';
import DataTable from '../../components/ui/DataTable';
import RuleForm from '../../components/ui/RuleForm';
import Headline from '../../components/ui/Headline';
import DeadlineStrip from '../../components/pictures/DeadlineStrip';
import { stripPoints } from '../../components/pictures/model';
import { Page, amount, btn, col, date, dmy, useData } from '../shared';

// the next step for each form; Vouchsafe works on purchases, so it has no page for the sales return
const todo = (r) => (r.days_left < 0 ? ['Due date has passed. Vouchsafe does not know if it was filed.']
  : r.form === 'GSTR-3B' ? ['Open the GSTR-3B draft', '#gstr3b']
  : r.form === 'PMT-06 payment' ? ['Check the input credit first', '#return-pack']
  : r.form === 'CMP-08' ? ['Pay on the portal'] : ['Sales return: file on the portal']);

export function Deadlines() {
  const { data, error, failed, loading, load } = useData('/api/deadlines');
  const rules = useData('/api/rules');
  const bar = rules.data?.rules.find((r) => r.id === 'gst.time_bar');
  const msme = rules.data?.rules.find((r) => r.id === 'msme.payment_due');
  const fee = rules.data?.rules.find((r) => r.id === 'gst.late_fee');
  const rows = data?.rows ?? [];
  const cards = [...new Set(rows.map((r) => r.rule))];
  const next = rows.find((r) => r.days_left >= 0);
  const past = rows.filter((r) => r.days_left < 0).length;
  const soon = rows.filter((r) => r.days_left >= 0 && r.days_left <= 30).length;
  const calendar = () => Object.assign(document.createElement('a'), { href: route('/api/deadlines.ics'), download: '' }).click();
  return (
    <Page title="Deadlines" sub="From the filing-calendar rule card. Check the portal for any extension." error={error} failed={failed} retry={load}
          actions={<button type="button" className={btn} onClick={calendar}>Add to calendar (.ics)</button>}>
      {data && next && (
        <Headline eyebrow={`${data.client} · filing dates`}
                  lead={`Next: ${next.form} for ${next.period}, due ${dmy(next.due)}${next.days_left === 0 ? ', today.' : `, in ${next.days_left} day${next.days_left === 1 ? '' : 's'}.`}`}
                  figures={[{ label: 'Past the due date', value: past, tone: past ? 'danger' : undefined },
                    { label: 'Due in the next 30 days', value: soon, tone: soon ? 'warning' : undefined }]} />
      )}
      {data && <DeadlineStrip points={stripPoints(rows.map((r) => ({ date: r.due, days_left: r.days_left, label: r.form })))} />}
      <DataTable name="deadlines" loading={loading} rows={rows} columns={[
        col('client', 'Client', () => data.client, { hide: true }),  // the header already says which client
        col('form', 'Return'), col('period', 'For'), date('due', 'Due'),
        col('days_left', 'Days left', undefined, { right: true, render: (r) => r.days_left < 0
          ? <strong className="text-red-700">{-r.days_left} day{r.days_left === -1 ? '' : 's'} past</strong>
          : r.days_left === 0 ? 'Due today' : r.days_left }),
        // one rule card for every row is said once, under the table
        col('rule', 'Rule card', (r) => r.rule, { hide: cards.length < 2, render: (r) => <span className="font-mono text-xs">{r.rule}</span> }),
        col('action', 'What to do', (r) => todo(r)[0], { render: (r) => { const [words, href] = todo(r);
          return href ? <a className="font-semibold text-accent-700 underline" href={href}>{words}</a> : words; } })]} />
      <p className="text-sm text-gray-600">You file on the GST portal; Vouchsafe prepares the figures.{cards.length === 1 && <> Dates from rule card <span className="font-mono text-xs">{cards[0]}</span>.</>}</p>
      {data && (
        <section aria-labelledby="closing" className="space-y-3">
          <h2 id="closing" className="font-bold text-gray-900">Estimated three-year filing limits</h2>
          <p className="text-sm text-gray-700">GSTR-1 and GSTR-3B only. Estimates use the current scheme and standard due dates. Verify earlier schemes, filing status, extensions, exceptions and portal availability.</p>
          {data.closing.length ? (
            <DataTable name="closing" rows={data.closing} columns={[
              col('form', 'Return'), col('period', 'For'), date('due', 'Assumed due date'), date('last_day', 'Estimated limit'),
              col('days_left', 'Days left', undefined, { right: true })]} />
          ) : <p className="text-sm text-gray-700">No GSTR-1 or GSTR-3B estimates in the next 90 days for this scheme. Other returns were not checked.</p>}
          {bar && <RuleForm rule={bar} fold />}
        </section>
      )}
      {data?.msme && (
        <section aria-labelledby="msme" className="space-y-3">
          <h2 id="msme" className="font-bold text-gray-900">Pay these small suppliers on time</h2>
          <p className="text-sm text-gray-700">For qualifying suppliers, count from acceptance. Written terms are capped at 45 days. Without written terms, allow 15 days. Verify delivery, objections, terms and outstanding amounts. A year-end balance alone does not establish a tax adjustment.</p>
          {data.msme.rows.length ? (
            <DataTable name="msme" rows={data.msme.rows} columns={[
              col('supplier', 'Supplier'), col('invoice_no', 'Invoice'), amount('amount', 'Invoice total'),
              amount('balance_due', 'Known balance'), date('accepted_on', 'Accepted'), date('pay_by', 'Pay by'),
              col('days_left', 'Payment check', (r) => r.days_left ?? r.reason, { render: (r) => r.pay_by == null
                ? <span className="text-amber-900">{r.reason}</span> : (r.late
                ? <strong className="text-red-700">{-r.days_left} day{r.days_left === -1 ? '' : 's'} past due if unpaid</strong> : r.days_left === 0 ? 'Due today' : `${r.days_left} days left`) })]} />
          ) : <p className="text-sm text-gray-700">No open invoices identified for the known supplier records. Check missing Udyam and payment details.</p>}
          {data.msme.excluded.map((e) => <p key={e.supplier} className="text-sm text-gray-700">{e.supplier}: {e.why}</p>)}
          {msme && <RuleForm rule={msme} fold />}
        </section>
      )}
      {fee && <RuleForm rule={fee} fold />}
    </Page>
  );
}
