import React, { useMemo, useState } from 'react';
import { Search, X } from 'lucide-react';
import Badge from './ui/Badge';
import { STATUS, WORKFLOW } from '../status';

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
  needs: { label: 'Needs you first', by: (a, b) => RANK(a.status) - RANK(b.status) || a.title.localeCompare(b.title) },
  supplier: { label: 'Supplier A–Z', by: (a, b) => a.title.localeCompare(b.title) },
  workflow: { label: 'Workflow', by: (a, b) => a.workflow.localeCompare(b.workflow) || a.title.localeCompare(b.title) },
};

// `group` is the filter in use; the summary tiles above set it too.
export default function CaseQueue({ cases, selectedId, onSelect, group, onGroup, loading = false }) {
  const [query, setQuery] = useState('');
  const setGroup = onGroup;
  const [sort, setSort] = useState('needs');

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
      <div className="px-5 pt-4 pb-3 space-y-2.5">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-sm font-semibold text-ink">Cases this month <span className="font-normal text-ink-muted">({cases.length})</span></h2>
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
          <label className="flex shrink-0 items-center gap-1.5 text-xs text-gray-500"><span className="sr-only">Sort</span>
            <select className="form-input-base py-1 text-xs" value={sort} onChange={(e) => setSort(e.target.value)}>
              {Object.entries(SORTS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
            </select>
          </label>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div role="group" aria-label="Show" className="flex flex-wrap gap-1.5">
            {Object.entries(GROUPS).map(([k, g]) => (
              <button key={k} type="button" aria-pressed={group === k} onClick={() => setGroup(k)}
                      className={`rounded-md border px-2.5 py-1 text-xs font-semibold transition-colors duration-150 ${group === k
                        ? 'border-accent-600 bg-accent-600 text-white' : 'border-line bg-panel text-ink-muted hover:border-line-strong hover:text-ink'}`}>
                {g.label} <span className={`tabular-nums ${group === k ? 'text-accent-100' : 'text-gray-500'}`}>{counts[k]}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
      <div className="relative">
      {/* the khata's red margin line */}
      <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 left-8 border-l-[1.5px] border-margin" />
      <table className="w-full text-base">
        <thead className="border-y border-line-strong bg-page text-xs text-ink-muted">
          <tr>
            <th className="text-left pl-12 pr-5 py-2 font-semibold whitespace-nowrap">Supplier and invoice</th>
            <th className="text-left px-5 py-2 font-semibold whitespace-nowrap">Workflow and status</th>
          </tr>
        </thead>
        <tbody>
          {loading && [0, 1, 2, 3, 4].map((i) => (
            <tr key={i} className="border-t border-rule" aria-hidden="true">
              <td className="pl-12 pr-5 py-3"><div className="skeleton h-4 w-48" /><div className="skeleton mt-2 h-3 w-64" /></td>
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
                className={`border-t border-rule cursor-pointer transition-colors duration-150 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent-600 ${selected ? 'bg-accent-50 shadow-[inset_3px_0_0_var(--color-accent-600)]' : 'hover:bg-page'}`}
              >
                <td className="pl-12 pr-5 py-3">
                  <span className="block font-semibold text-ink">{c.title}</span>
                  <span className="block text-sm text-ink-muted">{WORKFLOW[c.workflow]?.issue}</span>
                </td>
                <td className="px-5 py-3 w-0">
                  <div className="flex flex-col items-start gap-1 whitespace-nowrap">
                    <Badge variant="accent" size="xs">{WORKFLOW[c.workflow]?.label ?? c.workflow}</Badge>
                    <Badge variant={st.variant} size="xs" dot>{st.label}</Badge>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      </div>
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
