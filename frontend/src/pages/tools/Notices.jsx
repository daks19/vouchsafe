import { caseHref } from '../../api';
import NoticeReader from '../../components/bills/NoticeReader';
import RuleForm from '../../components/ui/RuleForm';
import { useHash } from '../work/Today';
import { splitHash } from '../../route';
import { Page, useData } from '../shared';

const CHECK_37A = ['Whether the supplier filed GSTR-3B by the cut-off (look at the portal)', 'That this is the same invoice number and date as in the books'];

// Rule 37A, filled in from a case when one is named (#notices?case=...). The rest stays as rule cards.
export function Notices() {
  useHash();
  const id = splitHash(window.location.hash).params.get('case');
  const c = useData(id ? `/api/cases/${encodeURIComponent(id)}` : null);
  const f = c.data?.facts;
  const rules = useData('/api/rules');
  const list = ['itc.rule_37a', 'gst.drc01c_trigger', 'demand.section', 'notice.reply_time'].map((i) => rules.data?.rules.find((r) => r.id === i)).filter(Boolean);
  const prefill = f?.invoice_date ? { invoice_date: f.invoice_date } : null;
  return (
    <Page title="Rule 37A and notices" sub="Reversal dates, the DRC-01C check and which section applies. For the CA to read, not advice." error={rules.error || c.error} failed={rules.failed || c.failed} retry={rules.load}>
      <NoticeReader />
      {id && f && <p className="text-sm text-gray-800">For {f.supplier}, invoice {f.invoice_no}. <a className="font-semibold text-accent-700 underline" href={caseHref(id)}>Back to the case</a></p>}
      {list.map((r) => (r.id === 'itc.rule_37a' ? <RuleForm key={`${r.id}-${id}-${!!f}`} rule={r} prefill={prefill} checks={id ? CHECK_37A : null} /> : <RuleForm key={r.id} rule={r} fold />))}
    </Page>
  );
}
