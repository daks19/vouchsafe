import React from 'react';
import { plural } from '../../pages/shared';
import { WINDOW_DAYS } from './model';

const day = (iso) => new Date(`${iso}T00:00:00+05:30`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' });
const inDays = (n) => (n === 0 ? 'today' : n === 1 ? 'tomorrow' : `in ${n} days`);
const say = (p) => `${p.label}, ${day(p.date)}, ${inDays(p.days_left)}`;

// The next 45 days as a line: today at the left, a dot for each due date, the words underneath.
export default function DeadlineStrip({ points, compact = false }) {
  if (!points.length) return <p className="text-sm text-gray-700">No due dates in the next {WINDOW_DAYS} days.</p>;
  return (
    <figure className={compact ? 'mt-3' : 'card p-4 sm:p-5'}>
      <figcaption className="text-sm font-semibold text-gray-900">Next: {say(points[0])}.</figcaption>
      <div className="relative mx-2 mt-9 h-1.5 rounded-full bg-gray-200 [print-color-adjust:exact]" aria-hidden="true">
        <span className="absolute -top-1 left-0 h-3.5 w-1 -translate-x-1/2 rounded bg-gray-900 [print-color-adjust:exact]" />
        {/* shortcut: dates a few days apart can overlap their labels; the list below always has them */}
        {points.map((p, i) => (
          <span key={`${p.date}${p.label}`} style={{ left: `${p.at * 100}%` }}
                className={`absolute -top-1 h-3.5 w-3.5 -translate-x-1/2 rounded-full border-2 border-white [print-color-adjust:exact] ${i === 0 ? 'bg-amber-600' : 'bg-accent-600'}`}>
            <span className={`absolute bottom-full mb-1 whitespace-nowrap text-xs font-semibold text-gray-700 ${p.at > 0.85 ? 'right-0' : p.at < 0.1 ? 'left-0' : 'left-1/2 -translate-x-1/2'}`}>{day(p.date)}</span>
          </span>
        ))}
      </div>
      <p className="mt-1.5 flex justify-between text-xs text-gray-600" aria-hidden="true"><span>Today</span><span>{plural(WINDOW_DAYS, 'day')}</span></p>
      {!compact && (
        <ol className="mt-3 space-y-1 text-sm text-gray-800">
          {points.map((p) => <li key={`${p.date}${p.label}`}><span className="font-semibold">{day(p.date)}</span> · {p.label} <span className="text-gray-600">({inDays(p.days_left)})</span></li>)}
        </ol>
      )}
    </figure>
  );
}

