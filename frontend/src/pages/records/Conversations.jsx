import DataTable from '../../components/ui/DataTable';
import { Page, caseLink, col, useData, when } from '../shared';

export function Conversations() {
  const { data, error, loading, load } = useData('/api/conversations');
  return (
    <Page title="Conversations" sub="Every message sent and reply heard, across cases." error={error} retry={load}>
      <DataTable name="conversations" loading={loading} rows={data?.messages ?? []} empty="No messages yet. Approve a question on a case; it and every reply show here." emptyAction={{ label: 'Open the CA\'s day', href: '#today' }}
                 columns={[col('at', 'When', undefined, { render: (r) => when(r.at) }), col('person', 'Person'), col('language', 'Language'), col('direction', 'Direction'),
                   col('text', 'Message', undefined, { render: (r) => <span>{r.text} {caseLink(r)}</span> })]} />
    </Page>
  );
}
