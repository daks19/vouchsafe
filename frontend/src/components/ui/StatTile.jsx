import React from 'react';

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
  const classes = TONES[value === 0 ? 'neutral' : tone];  // zero is nothing to do: never a warning colour
  const Tag = onClick ? 'button' : 'div';
  return (
    <Tag {...(onClick ? { type: 'button', onClick, 'aria-pressed': pressed } : {})}
         className={`w-full rounded-xl border py-3 px-2 text-center transition-[box-shadow,transform] duration-150 ${classes} ${strong && value !== 0 ? 'ring-2 ring-amber-400' : ''}
           ${onClick ? 'cursor-pointer hover:-translate-y-0.5 hover:shadow-md motion-reduce:hover:translate-y-0' : ''} ${pressed ? 'shadow-[inset_0_-3px_0_currentColor]' : ''}`}>
      {Icon && <Icon className="w-4 h-4 mx-auto mb-1 opacity-80" />}
      <span className="font-display font-bold block tabular-nums text-3xl">{value}</span>
      <span className="text-xs font-semibold">{label}</span>
    </Tag>
  );
}
