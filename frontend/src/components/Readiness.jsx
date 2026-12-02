import React from 'react';

// Readiness for the period: cases resolved out of all cases (a case handed to the CA or declined is not resolved).
// A full ring that fills with the resolved share; the numbers sit inside as page text, readable at any size.
const SIZE = 92, STROKE = 9, R = (SIZE - STROKE) / 2, C = 2 * Math.PI * R;

export default function Readiness({ resolved, total, children, loading = false }) {
  const pct = total ? resolved / total : 0;
  const tone = pct === 1 ? 'text-emerald-500' : pct >= 0.5 ? 'text-amber-500' : 'text-accent-600';
  return (
    <div className="card p-5 space-y-4" aria-busy={loading}>
      {loading ? (
        <div className="flex items-center gap-5" aria-hidden="true">
          <div className="skeleton shrink-0 rounded-full" style={{ width: SIZE, height: SIZE }} />
          <div className="flex-1 space-y-2"><div className="skeleton h-3 w-32" /><div className="skeleton h-5 w-52" /><div className="skeleton h-3 w-64" /></div>
        </div>
      ) : (
      <div className="flex items-center gap-5">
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
            <span className={`font-display text-2xl font-bold tabular-nums ${pct === 0 ? 'text-gray-700' : tone}`}>{resolved}</span>
            <span className="mt-1 text-xs font-medium text-gray-500">of {total}</span>
          </span>
        </div>
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.15em] text-gray-500">Ready for the period</p>
          <p className="text-lg font-display font-bold text-gray-800">{resolved} of {total} cases resolved</p>
          <p className="text-xs text-gray-500 mt-1">Vouchsafe prepares. A person approves and files.</p>
        </div>
      </div>
      )}
      {loading ? <div className="grid grid-cols-4 gap-3" aria-hidden="true">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-[74px] rounded-xl" />)}</div> : children}
    </div>
  );
}
