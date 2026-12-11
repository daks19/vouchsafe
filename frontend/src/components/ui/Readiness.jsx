import React from 'react';

// Readiness for the period: cases resolved out of all cases (a case handed to the CA or declined is not resolved).
export default function Readiness({ resolved, total }) {
  return (
    <div className="space-y-1">
      <p className="text-xs font-semibold text-gray-700">{resolved} of {total} cases resolved{total > 0 && resolved === total ? '. Nothing left this period.' : ''}</p>
      <div role="progressbar" aria-label="Cases resolved" aria-valuenow={resolved} aria-valuemin={0} aria-valuemax={total || 1}
           className="h-2 overflow-hidden rounded-full bg-gray-200">
        <div className="h-full rounded-full bg-emerald-600 transition-[width] duration-500 motion-reduce:transition-none" style={{ width: `${total ? (100 * resolved) / total : 0}%` }} />
      </div>
    </div>
  );
}
