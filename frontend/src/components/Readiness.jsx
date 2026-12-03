import React from 'react';

// Readiness for the period: cases resolved out of all cases (a case handed to the CA or declined is not resolved).
// One slim row (the ring, then the tiles passed as children) so the case list starts high on a 1280x720 projector.
const SIZE = 72, STROKE = 7, R = (SIZE - STROKE) / 2, C = 2 * Math.PI * R;

export default function Readiness({ resolved, total, children, loading = false }) {
  const pct = total ? resolved / total : 0;
  const tone = pct === 1 ? 'text-emerald-500' : pct >= 0.5 ? 'text-amber-500' : 'text-accent-600';
  return (
    <div className="card p-4 space-y-2.5" aria-busy={loading}>
      {loading ? (
        <div className="flex items-center gap-3" aria-hidden="true">
          <div className="skeleton shrink-0 rounded-full" style={{ width: SIZE, height: SIZE }} />
          <div className="grid flex-1 grid-cols-4 gap-2">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-[72px] rounded-lg" />)}</div>
        </div>
      ) : (
        <div className="flex items-center gap-3">
          <div className="relative shrink-0" style={{ width: SIZE, height: SIZE }} role="img"
               aria-label={`${resolved} of ${total} cases resolved`}>
            <svg width={SIZE} height={SIZE} className="-rotate-90" aria-hidden="true">
              <circle cx={SIZE / 2} cy={SIZE / 2} r={R} fill="none" stroke="#eef2f6" strokeWidth={STROKE} />
              {pct > 0 && (
                <circle cx={SIZE / 2} cy={SIZE / 2} r={R} fill="none" stroke="currentColor" strokeWidth={STROKE}
                        strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - pct)}
                        className={`${tone} transition-[stroke-dashoffset] duration-700 ease-out motion-reduce:transition-none`} />
              )}
            </svg>
            <span className="absolute inset-0 flex flex-col items-center justify-center leading-none">
              <span className={`font-book text-xl font-semibold tabular-nums ${pct === 0 ? 'text-gray-700' : tone}`}>{resolved}</span>
              <span className="mt-0.5 text-xs font-medium text-gray-500">of {total}</span>
            </span>
          </div>
          <div className="min-w-0 flex-1">{children}</div>
        </div>
      )}
      <p className="text-xs text-ink-muted">
        <span className="font-semibold text-ink">Ready for the period: {resolved} of {total} cases resolved.</span>{' '}
        Vouchsafe prepares. A person approves and files.
      </p>
    </div>
  );
}
