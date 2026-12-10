import { route } from '../../api';
import DataTable from '../../components/ui/DataTable';
import RuleForm from '../../components/ui/RuleForm';
import { Page, btn, col, date, useData } from '../shared';

export function Deadlines() {
  const { data, error, loading, load } = useData('/api/deadlines');
  const rules = useData('/api/rules');
  const fee = rules.data?.rules.find((r) => r.id === 'gst.late_fee');
  const calendar = () => Object.assign(document.createElement('a'), { href: route('/api/deadlines.ics'), download: '' }).click();
  return (
    <Page title="Deadlines" sub="From the filing-calendar rule card. Check the portal for any extension." error={error} retry={load}
          actions={<button type="button" className={btn} onClick={calendar}>Add to calendar (.ics)</button>}>
      <DataTable name="deadlines" loading={loading} rows={data?.rows ?? []} columns={[col('client', 'Client', () => data.client), col('form', 'Return'), col('period', 'For'), date('due', 'Due'),
        col('days_left', 'Days left', undefined, { right: true, render: (r) => r.days_left < 0
          ? <strong className="text-red-700">{-r.days_left} day{r.days_left === -1 ? '' : 's'} past</strong>
          : r.days_left === 0 ? 'Due today' : r.days_left }),
        col('rule', 'Rule card', (r) => r.rule, { render: (r) => <span className="font-mono text-xs">{r.rule}</span> }),
        col('action', 'What to do', (r) => (r.days_left < 0 ? 'Due date has passed. Vouchsafe does not know if it was filed.'
          : 'Prepare the return pack; you file on the portal'), { render: (r) => (r.days_left < 0
          ? <span>Due date has passed. Vouchsafe does not know if it was filed.</span>
          : <a className="font-semibold text-accent-700 underline" href="#return-pack">Prepare the return pack</a>) })]} />
      <p className="text-sm text-gray-600">You file on the GST portal; Vouchsafe prepares the figures.</p>
      {fee && <RuleForm rule={fee} fold />}
    </Page>
  );
}
