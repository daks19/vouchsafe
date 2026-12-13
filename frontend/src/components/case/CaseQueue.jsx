import React, { useMemo, useState } from 'react';
import { Search, X } from 'lucide-react';
import Badge from '../ui/Badge';
import Readiness from '../ui/Readiness';
import { STATUS, WORKFLOW } from '../../status';

// Which statuses each filter chip covers. "Needs you" first is also the default order.
export const GROUPS = {
  all: { label: 'All', has: () => true },
  open: { label: 'Open', has: (s) => !['resolved', 'declined'].includes(s) },
  you: { label: 'Waiting on you', has: (s) => ['waiting_approval', 'waiting_ca', 'needs_retry'].includes(s) },
  others: { label: 'Waiting on others', has: (s) => ['waiting_reply', 'waiting_supplier'].includes(s) },
  done: { label: 'Resolved', has: (s) => ['resolved', 'declined'].includes(s) },
};
const RANK = (s) => (GROUPS.you.has(s) ? 0 : GROUPS.others.has(s) ? 1 : 2);
const SORTS = {
  money: { label: 'Most at stake first', by: (a, b) => a.rank - b.rank },
  needs: { label: 'Needs you first', by: (a, b) => RANK(a.status) - RANK(b.status) || a.title.localeCompare(b.title) },
  supplier: { label: 'Supplier A–Z', by: (a, b) => a.title.localeCompare(b.title) },
  workflow: { label: 'Workflow', by: (a, b) => a.workflow.localeCompare(b.workflow) || a.title.localeCompare(b.title) },
};

// `group` is the filter in use; the summary tiles above set it too.
const n = (k, word) => `${k} ${word}${k === 1 ? '' : 's'}`;

export default function CaseQueue({ cases, readiness, atStake, parts, selectedId, onSelect, group, onGroup, loading = false }) {
  const [query, setQuery] = useState('');
  const setGroup = onGroup;
  const [sort, setSort] = useState('money');

  const counts = useMemo(() => Object.fromEntries(Object.entries(GROUPS).map(([k, g]) => [k, cases.filter((c) => g.has(c.status)).length])), [cases]);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return cases
      .filter((c) => GROUPS[group].has(c.status))
      .filter((c) => !q || c.title.toLowerCase().includes(q) || (WORKFLOW[c.workflow]?.issue ?? '').toLowerCase().includes(q))
      .sort(SORTS[sort].by);
  }, [cases, query, group, sort]);

  return (
    <div className="card overflow-hidden" aria-busy={loading}>
      <div className="px-5 pt-4 pb-3 space-y-3">
        {readiness && <Readiness {...readiness} />}
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-sans text-sm font-bold text-gray-900">Cases this month <span className="font-normal text-gray-600">({cases.length})</span>
            {atStake && <span className="block font-normal text-gray-700"><span className="font-display text-3xl font-bold tabular-nums text-gray-900">{atStake}</span> GST at stake on {n(parts?.cases ?? 0, 'open case')}</span>}
            {parts && <span className="block text-xs font-normal text-gray-600">
              {[parts.held_bills > 0 && `${parts.held} held back on ${n(parts.held_bills, 'bill')}`,
                parts.portal_bills > 0 && `${parts.portal_only} on ${n(parts.portal_bills, 'portal invoice')} with no bill`].filter(Boolean).join(', ')}
              {' · '}<a href="#return-pack" className="font-semibold text-accent-700 underline">What these mean</a></span>}
          </h2>
          <label className="relative ml-auto min-w-[8rem] flex-1 max-w-xs">
            <span className="sr-only">Search cases</span>
            <Search aria-hidden="true" className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
            <input className="form-input-base w-full py-1.5 text-sm" style={{ paddingLeft: '2rem', paddingRight: '2rem' }}
                   placeholder="Supplier, invoice or issue" value={query}
                   onChange={(e) => setQuery(e.target.value)} />
            {query && (
              <button type="button" aria-label="Clear search" onClick={() => setQuery('')}
                      className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded p-1 text-gray-500 hover:text-gray-700"><X className="h-3.5 w-3.5" /></button>
            )}
          </label>
          <label className="flex shrink-0 items-center text-xs text-gray-600"><span className="sr-only">Sort</span>
            <select className="form-input-base py-1 text-xs" value={sort} onChange={(e) => setSort(e.target.value)}>
              {Object.entries(SORTS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
            </select>
          </label>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div role="group" aria-label="Show" className="flex flex-wrap gap-1.5">
            {Object.entries(GROUPS).map(([k, g]) => (
              <button key={k} type="button" aria-pressed={group === k} onClick={() => setGroup(k)}
                      className={`rounded-full border px-3 py-1 text-xs font-semibold transition-colors duration-150 ${group === k
                        ? 'border-accent-600 bg-accent-600 text-white' : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300 hover:text-gray-900'}`}>
                {g.label} <span className={`tabular-nums ${group === k ? 'text-accent-100' : 'text-gray-600'}`}>{counts[k]}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
      <table className="w-full text-base">
        <thead className="sr-only">
          <tr>
            <th className="text-left px-5 py-2 font-bold whitespace-nowrap">Case</th>
            <th className="text-left px-5 py-2 font-bold whitespace-nowrap">Status</th>
          </tr>
        </thead>
        <tbody>
          {loading && [0, 1, 2, 3, 4].map((i) => (
            <tr key={i} className="border-t border-gray-100" aria-hidden="true">
              <td className="px-5 py-3"><div className="skeleton h-4 w-48" /><div className="skeleton mt-2 h-3 w-64" /></td>
              <td className="px-5 py-3 w-0"><div className="skeleton h-4 w-28" /><div className="skeleton mt-2 h-4 w-24" /></td>
            </tr>
          ))}
          {shown.map((c) => {
            const st = STATUS[c.status] ?? { label: c.status, variant: 'neutral' };
            const selected = c.case_id === selectedId;
            return (
              <tr
                key={c.case_id}
                onClick={() => onSelect(c.case_id)}
                onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onSelect(c.case_id)}
                tabIndex={0}
                aria-selected={selected}
                className={`max-sm:block border-t border-gray-100 cursor-pointer transition-colors duration-150 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent-600 ${selected ? 'bg-accent-100 shadow-[inset_5px_0_0_var(--color-accent-600)]' : 'hover:bg-gray-50'}`}
              >
                <td className="px-5 py-4 max-sm:block max-sm:pb-1">
                  <span className="block font-display text-lg font-semibold leading-snug text-gray-900">{c.title}</span>
                  <span className="mt-0.5 block text-sm text-gray-600">{WORKFLOW[c.workflow]?.issue}</span>
                  {sort === 'money' && c.why_first && <span className="mt-0.5 block text-sm text-gray-700">{c.why_first}</span>}
                  {c.also?.length > 0 && <span className="mt-0.5 block text-sm text-accent-800">One message with {c.also.join(', ')}</span>}
                </td>
                <td className="w-44 px-5 py-4 text-right align-top max-sm:block max-sm:w-auto max-sm:pt-0 max-sm:text-left">
                  {c.stake && <span className="block whitespace-nowrap font-display text-xl font-bold tabular-nums text-gray-900">{c.stake.amount}</span>}
                  {/* only a problem gets a badge; the usual states stay quiet */}
                  <span className="mt-0.5 flex justify-end max-sm:justify-start">
                    {st.variant === 'danger' ? <Badge variant={st.variant} size="xs" icon={st.icon}>{st.label}</Badge> : <span className="text-xs leading-snug text-gray-600">{c.stake && <>{c.stake.label}<br /></>}{st.label}</span>}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {!loading && shown.length === 0 && (
        <div className="px-5 py-8 text-center text-sm text-gray-600">
          {query ? <>No cases match “{query}”.</> : <>No cases here.</>}{' '}
          {(query || group !== 'all') && (
            <button type="button" className="font-semibold text-accent-700 underline" onClick={() => { setQuery(''); setGroup('all'); }}>Show all cases</button>
          )}
        </div>
      )}
    </div>
  );
}
