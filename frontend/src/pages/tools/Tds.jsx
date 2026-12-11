import RuleForm from '../../components/ui/RuleForm';
import { Page, useData } from '../shared';

export function Tds() {
  const rules = useData('/api/rules');
  const list = ['tds.deductor_gate', 'tds.contractor'].map((i) => rules.data?.rules.find((r) => r.id === i)).filter(Boolean);
  return (
    <Page title="TDS on contract work" sub="Whether this business has to deduct TDS, and how much on a contractor's bill. Buying goods is not contract work." error={rules.error} failed={rules.failed} retry={rules.load}>
      {list.map((r) => <RuleForm key={r.id} rule={r} initial={r.id === 'tds.contractor' ? { payee_has_pan: true } : {}} />)}
    </Page>
  );
}
