import React from 'react';

// A count on a flat tile (Ledger). Adapted from IPO SHERPA's ui/StatTile.jsx.
const TONES = {
  // -700 numbers and captions on white keep well above 4.5:1 contrast
  success: 'text-emerald-700',
  warning: 'text-amber-700',
  danger:  'text-red-700',
  neutral: 'text-ink',
  accent:  'text-accent-700',
};

// With onClick it is a filter button (pressed while its filter is on).
export default function StatTile({ value, label, tone = 'neutral', icon: Icon, strong = false, onClick, pressed }) {
  const classes = TONES[tone];
  const Tag = onClick ? 'button' : 'div';
  return (
    <Tag {...(onClick ? { type: 'button', onClick, 'aria-pressed': pressed } : {})}
         className={`w-full rounded-lg border py-3 px-2 text-center transition-colors duration-150 ${classes} ${strong ? 'bg-amber-50 border-amber-300' : 'bg-panel border-line'}
           ${onClick ? 'cursor-pointer hover:border-line-strong' : ''} ${pressed ? 'shadow-[inset_0_-3px_0_currentColor]' : ''}`}>
      {Icon && <Icon className="w-4 h-4 mx-auto mb-1 opacity-80" />}
      <span className="font-book font-semibold block tabular-nums text-3xl"><span key={value} className="animate-pop">{value}</span></span>
      <span className="text-xs font-semibold text-ink-muted">{label}</span>
    </Tag>
  );
}
