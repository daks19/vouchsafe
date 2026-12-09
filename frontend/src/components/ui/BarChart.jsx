import React, { useId, useState } from 'react';

// A small horizontal bar chart: each bar is a row with its label and count in text, so it reads without the
// picture; "View data table" shows the same figures as a table. With onPick a bar is a filter button.
export default function BarChart({ title, sub, rows, group, unit, onPick, picked }) {
  const [table, setTable] = useState(false);
  const id = useId();
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <figure className="card space-y-3 p-4" aria-labelledby={`${id}-t`}>
      <div className="flex flex-wrap items-start gap-2">
        <figcaption className="min-w-0">
          <h2 id={`${id}-t`} className="font-bold text-gray-900">{title}</h2>
          {sub && <p className="text-xs text-gray-600">{sub}</p>}
        </figcaption>
        <button type="button" aria-expanded={table} aria-controls={`${id}-d`} onClick={() => setTable(!table)}
                className="no-print ml-auto min-h-8 rounded-lg border border-gray-400 bg-white px-3 text-xs font-semibold text-gray-800 hover:bg-gray-50">
          {table ? 'Hide data table' : 'View data table'}
        </button>
      </div>
      <ul className="stagger space-y-2">
        {rows.map((r) => {
          const bar = (
            <>
              <span className="flex justify-between gap-2 text-sm text-gray-800">
                <span>{r.label}</span><span className="font-semibold tabular-nums">{r.value}<span className="sr-only"> {unit}</span></span>
              </span>
              <svg aria-hidden="true" className="mt-1 block h-3 w-full" preserveAspectRatio="none" viewBox="0 0 100 10">
                <rect width="100" height="10" rx="2" className="fill-gray-100" />
                <rect width={(100 * r.value) / max} height="10" rx="2" className={`bar-grow ${r.fill ?? 'fill-accent-600'}`} />
              </svg>
            </>
          );
          return (
            <li key={r.key}>
              {onPick ? (
                <button type="button" aria-pressed={picked === r.key} onClick={() => onPick(picked === r.key ? null : r.key)}
                        className={`block w-full rounded-md px-1 py-0.5 text-left hover:bg-gray-50 ${picked === r.key ? 'bg-accent-50 ring-2 ring-accent-600' : ''}`}>{bar}</button>
              ) : bar}
            </li>
          );
        })}
      </ul>
      {table && (
        <table id={`${id}-d`} className="w-full text-sm">
          <caption className="sr-only">{title}</caption>
          <thead><tr className="border-b border-gray-200 text-xs text-gray-700"><th className="py-1 text-left font-semibold">{group}</th>
            <th className="py-1 text-right font-semibold capitalize">{unit}</th></tr></thead>
          <tbody>
            {rows.map((r) => <tr key={r.key} className="border-t border-gray-100"><td className="py-1">{r.label}</td><td className="py-1 text-right tabular-nums">{r.value}</td></tr>)}
          </tbody>
        </table>
      )}
    </figure>
  );
}
