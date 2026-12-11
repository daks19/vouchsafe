import React from 'react';
import { money } from '../../pages/shared';
import { plainLine, widths } from './model';

const SENTENCE = 'GSTR-3B Table 4 in plain words: what you can claim and what your CA adds.';
const HEADS = [['igst', 'IGST', 'bg-accent-600'], ['cgst', 'CGST', 'bg-emerald-600'], ['sgst', 'SGST', 'bg-amber-500'], ['cess', 'Cess', 'bg-gray-400']];

// the form's lines in words
function Lines({ rows }) {
  return (
    <ul className="mt-3 divide-y divide-gray-100">
      {rows.map((r) => {
        const p = plainLine(r);
        return (
          <li key={r.code} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-2">
            <p className="min-w-0 flex-1 basis-56 text-sm text-gray-900">
              <span aria-hidden="true" className={`mr-2 inline-block w-3 font-bold ${p.filled ? 'text-emerald-700' : 'text-gray-500'}`}>{p.filled ? '✓' : '–'}</span>
              <span className="font-semibold">{p.meaning}</span> <span className="whitespace-nowrap font-mono text-xs text-gray-600">{p.code}</span>
              {!p.filled && <span className="block pl-5 text-xs text-gray-600">{p.ifEmpty}</span>}
            </p>
            <p className={`text-sm tabular-nums ${p.filled ? 'font-bold text-gray-900' : 'text-gray-600'}`}>{p.filled ? money(r.total) : 'Not here'}</p>
          </li>
        );
      })}
    </ul>
  );
}

// GSTR-3B Table 4 said in plain words: the meaning first, the form's code small beside it.
export default function PlainGstr3b({ table4 }) {
  const claim = table4.find((r) => r.code === '4(A)(5)');
  const heads = HEADS.filter(([k]) => claim?.[k] != null);
  const w = widths(heads.map(([k]) => claim[k]));
  const empty = table4.filter((r) => !plainLine(r).filled);
  return (
    <div className="card p-4 sm:p-5">
      <p className="text-sm text-gray-800">{SENTENCE}</p>
      {claim?.total != null && heads.length > 0 && (
        <div className="mt-3">
          <div className="flex h-2.5 gap-0.5 overflow-hidden rounded-full bg-gray-100 [print-color-adjust:exact]" aria-hidden="true">
            {heads.map(([k, , tone], i) => <span key={k} className={`bar-grow h-full ${tone}`} style={{ width: `${w[i]}%` }} />)}
          </div>
          <ul className="mt-1.5 flex flex-wrap gap-x-4 text-sm text-gray-800">
            {heads.map(([k, name, tone]) => (
              <li key={k} className="inline-flex items-center gap-1.5">
                <span aria-hidden="true" className={`inline-block h-2.5 w-2.5 rounded-sm ${tone}`} />{name} <span className="font-semibold tabular-nums">{money(claim[k])}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <Lines rows={table4.filter((r) => plainLine(r).filled)} />
      {empty.length > 0 && (
        <details className="mt-2 border-t border-gray-100 pt-2">
          <summary className="min-h-8 cursor-pointer text-sm font-semibold text-gray-800">{empty.length} lines with no data here: your CA adds any that apply</summary>
          <Lines rows={empty} />
        </details>
      )}
    </div>
  );
}

