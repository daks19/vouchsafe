import React from 'react';

// A page's answer before its table: one plain sentence, a few figures, and how the rows split.
// Every figure arrives worked out (money by the server); this only lays it out. Colour always has a word beside it.
const INK = { danger: 'bg-red-600', warning: 'bg-amber-500', success: 'bg-emerald-600', info: 'bg-accent-500', neutral: 'bg-gray-300' };
const TEXT = { danger: 'text-red-700', warning: 'text-amber-800', success: 'text-emerald-700' };

export default function Headline({ eyebrow, lead, figures = [], split, picked, onPick }) {
  const parts = (split ?? []).filter((p) => p.count > 0);
  const total = parts.reduce((n, p) => n + p.count, 0);  // no bar when every count is zero
  const on = parts.some((p) => p.key === picked) ? picked : null;  // a filter outside the split dims nothing
  return (
    <section className="card animate-fade-in-up overflow-hidden p-0" aria-label="In short">
      <div className="grid gap-x-8 gap-y-3 px-4 py-3 sm:gap-y-4 sm:p-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
        <div className="min-w-0">
          {eyebrow && <p className="text-xs font-semibold uppercase tracking-[0.12em] text-gray-600">{eyebrow}</p>}
          <p className="serif mt-1 text-lg leading-snug text-gray-900 sm:text-2xl">{lead}</p>
        </div>
        {figures.length > 0 && (
          <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg bg-gray-200 sm:flex [&>:last-child:nth-child(odd)]:col-span-2">
            {figures.map((f) => (
              <div key={f.label} className="flex min-w-0 flex-col-reverse bg-white px-4 py-2.5 sm:min-w-[8.5rem]">
                <dt className="text-xs font-semibold text-gray-600">{f.label}</dt>
                <dd className={`serif text-xl font-bold tabular-nums sm:text-2xl ${TEXT[f.tone] ?? 'text-gray-900'}`}>
                  {f.href ? <a href={f.href} className="underline decoration-gray-300 underline-offset-4 hover:decoration-current">{f.value}</a> : f.value}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>
      {total > 0 && (
        <div className="border-t border-gray-200 bg-gray-50/60 px-4 py-2.5 sm:px-5 sm:py-3">
          <div className="bar-grow flex h-2.5 gap-0.5 overflow-hidden rounded-full bg-gray-100" aria-hidden="true">
            {parts.map((p) => <span key={p.key} className={`h-full transition-opacity ${INK[p.tone] ?? INK.neutral} ${on && on !== p.key ? 'opacity-30' : ''}`}
                                     style={{ flex: `${p.count} 1 0` }} />)}
          </div>
          <ul className="mt-1.5 flex flex-wrap gap-x-3 text-sm text-gray-800 sm:gap-x-4">
            {parts.map((p) => {
              const body = <><span aria-hidden="true" className={`inline-block h-2.5 w-2.5 rounded-sm ${INK[p.tone] ?? INK.neutral}`} />{p.label} <span className="font-semibold tabular-nums">{p.count}</span></>;
              return (
                <li key={p.key}>
                  {onPick ? (
                    <button type="button" aria-pressed={on === p.key} onClick={() => onPick(p.key)}
                            className={`inline-flex min-h-8 items-center gap-1.5 rounded-md px-1.5 hover:bg-white ${on === p.key ? 'bg-white ring-2 ring-accent-600' : ''}`}>{body}</button>
                  ) : <span className="inline-flex items-center gap-1.5 py-0.5">{body}</span>}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </section>
  );
}
