import React, { useEffect, useRef, useState } from 'react';

const still = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
const counts = (v) => Number.isInteger(v) && v > 0 && !still() && !document.hidden;  // a hidden tab never paints frames

// A whole number counts up from zero the first time it shows (0.6 s, easing out); later changes just pop.
// The count is only a picture: screen readers get the final value. Off under reduced motion.
function useCountUp(value) {
  const [shown, setShown] = useState(() => (counts(value) ? 0 : value));
  const started = useRef(false);
  useEffect(() => {
    if (started.current || !Number.isInteger(value)) { setShown(value); return undefined; }
    started.current = true;
    if (!counts(value)) { setShown(value); return undefined; }
    let raf;
    const t0 = performance.now();
    setShown(0);
    const end = setTimeout(() => setShown(value), 700);  // the final figure lands even if frames stop
    const step = (t) => {
      const k = Math.min(1, (t - t0) / 600);
      setShown(Math.round(value * (1 - (1 - k) ** 3)));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => { cancelAnimationFrame(raf); clearTimeout(end); setShown(value); };
  }, [value]);
  return shown;
}

// Big number on a tinted tile. Adapted from IPO SHERPA's ui/StatTile.jsx.
const TONES = {
  // -700 text on -50 tints keeps captions above 4.5:1 contrast
  success: 'bg-emerald-50 border-emerald-100 text-emerald-700',
  warning: 'bg-amber-50 border-amber-100 text-amber-700',
  danger:  'bg-red-50 border-red-100 text-red-700',
  neutral: 'bg-gray-50 border-gray-100 text-gray-600',
  accent:  'bg-accent-50 border-accent-100 text-accent-700',
};

// With onClick it is a filter button (pressed while its filter is on).
export default function StatTile({ value, label, tone = 'neutral', icon: Icon, strong = false, onClick, pressed }) {
  const classes = TONES[tone];
  const count = useCountUp(value);
  const Tag = onClick ? 'button' : 'div';
  return (
    <Tag {...(onClick ? { type: 'button', onClick, 'aria-pressed': pressed } : {})}
         className={`w-full rounded-xl border py-3 px-2 text-center transition-[box-shadow,transform] duration-150 ${classes} ${strong ? 'ring-2 ring-amber-400' : ''}
           ${onClick ? 'cursor-pointer hover:-translate-y-0.5 hover:shadow-md motion-reduce:hover:translate-y-0' : ''} ${pressed ? 'shadow-[inset_0_-3px_0_currentColor]' : ''}`}>
      {Icon && <Icon className="w-4 h-4 mx-auto mb-1 opacity-80" />}
      <span className="font-display font-bold block tabular-nums text-3xl"><span key={value} className="animate-pop" aria-hidden="true">{count}</span><span className="sr-only">{value}</span></span>
      <span className="text-xs font-semibold">{label}</span>
    </Tag>
  );
}
