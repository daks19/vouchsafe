import React from 'react';
import { money, plural } from '../../pages/shared';
import { INK } from '../ui/Headline';
import { flowLines, widths } from './model';

// Where the month's GST goes: one bar per kind of bill, with its figure and the reason in words.
export default function MoneyFlow({ itc, month }) {
  const lines = flowLines(itc);
  if (!lines.length) return null;
  const w = widths(lines.map((l) => l.gst));
  const ready = lines.find((l) => l.kind === 'ready');
  const lead = !ready ? 'None of it is ready to claim yet.'
    : lines.length === 1 ? `All of it, ${money(ready.gst)}, is ready to claim.`
      : `${money(ready.gst)} is ready to claim. The rest waits, for the reasons below.`;
  return (
    <section aria-labelledby="mf-h" className="card p-4 sm:p-5">
      <h2 id="mf-h" className="font-bold text-gray-900">Where {month}'s GST goes</h2>
      <p className="mt-1 text-sm text-gray-700">{lead}</p>
      <ul className="mt-3 space-y-3">
        {lines.map((l, i) => (
          <li key={l.kind}>
            <p className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
              <span className="font-semibold text-gray-900">{l.label}</span>
              <span className="tabular-nums text-gray-900"><span className="text-base font-bold">{money(l.gst)}</span> <span className="text-gray-600">· {plural(l.bills, 'bill')}</span></span>
            </p>
            <div className="mt-1 h-2.5 overflow-hidden rounded-full bg-gray-100 [print-color-adjust:exact]" aria-hidden="true">
              <span className={`bar-grow block h-full rounded-full ${INK[l.tone]}`} style={{ width: `${w[i]}%`, minWidth: '0.25rem' }} />
            </div>
            <p className="mt-1 text-xs text-gray-600">{l.why}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
