import { caseHref } from '../../api';
import { Check, Clock, Minus } from 'lucide-react';
import { useHash } from '../work/Today';
import { splitHash } from '../../route';
import { istDate, istTime, STATUS, WORKFLOW } from '../../status';
import { Page, btn, dmy, useData } from '../shared';

const TRACE_STATE = { done: [Check, 'text-emerald-700 bg-emerald-50', 'Done'], no: [Minus, 'text-gray-600 bg-gray-100', 'None'],
  not_yet: [Clock, 'text-amber-800 bg-amber-50', 'Not yet'] };

// Trace this bill: one case from the bill to the audit trail (#trace?case=...); without a case, the cases to pick from.
export function Trace() {
  useHash();
  const id = splitHash(window.location.hash).params.get('case');
  const t = useData(id ? `/api/cases/${encodeURIComponent(id)}/trace` : null);
  const list = useData(id ? null : '/api/cases');
  const f = t.data?.facts;
  return (
    <Page title="Trace a bill" sub="One bill from the photo to the audit trail: each step, when it happened and where it is recorded."
          error={t.error || list.error} failed={id ? t.failed : list.failed} retry={id ? t.load : list.load}
          actions={id && <a className={`${btn} inline-flex items-center`} href={caseHref(id)}>Open the case</a>}>
      {!id && list.data && (
        <ul className="card divide-y divide-gray-100">{list.data.cases.map((c) => (
          <li key={c.case_id}><a className="flex min-h-11 items-center justify-between gap-3 px-4 py-2 hover:bg-gray-50" href={`#trace?case=${encodeURIComponent(c.case_id)}`}>
            <span><span className="font-semibold text-gray-900">{c.title ?? c.case_id}</span> <span className="text-xs text-gray-600">{c.workflow}</span></span>
            <span className="text-sm font-semibold text-accent-700">Trace</span></a></li>))}
        </ul>)}
      {t.data && (
        <>
          <p className="text-base text-gray-900"><b>{f.supplier ?? f.ctin}</b>{f.invoice_no ? ` · invoice ${f.invoice_no}` : ''}{f.invoice_date ? ` · dated ${dmy(f.invoice_date)}` : ''}
            <span className="text-sm text-gray-600"> · {WORKFLOW[t.data.workflow]?.label ?? t.data.workflow} ({STATUS[t.data.status]?.label ?? t.data.status})</span></p>
          <ol className="card divide-y divide-gray-100">
            {t.data.steps.map((x, i) => { const [Icon, tone, word] = TRACE_STATE[x.state];
              return (
                <li key={x.step} className="flex gap-3 px-4 py-3">
                  <span className={`mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full ${tone}`} title={word}><Icon className="h-4 w-4" aria-hidden="true" /></span>
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-gray-900">{i + 1}. {x.step} <span className="sr-only">({word})</span>
                      {x.at && <span className="ml-2 text-xs font-normal text-gray-600">{istDate(x.at)} {istTime(x.at)}</span>}</p>
                    <p className={`text-sm [overflow-wrap:anywhere] ${x.state === 'done' ? 'text-gray-900' : 'text-gray-700'}`}>{x.text}</p>
                    <p className="text-xs text-gray-600">Source: {x.href ? <a className="font-semibold text-accent-700 underline" href={x.href}>{x.source}</a> : x.source}</p>
                  </div>
                </li>); })}
          </ol>
        </>)}
    </Page>
  );
}
