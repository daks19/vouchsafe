import React from 'react';

// Big number on a tinted tile. Adapted from IPO SHERPA's ui/StatTile.jsx.
// a plain white tile; only a figure that needs someone takes a colour, and only on the number
const TONES = { success: 'text-emerald-700', warning: 'text-amber-800', danger: 'text-red-700', neutral: 'text-gray-900', accent: 'text-gray-900' };

// With onClick it is a filter button (pressed while its filter is on).
export default function StatTile({ value, label, tone = 'neutral', icon: Icon, strong = false, onClick, pressed }) {
  const ink = TONES[value === 0 ? 'neutral' : tone];  // zero is nothing to do: never a warning colour
  const Tag = onClick ? 'button' : 'div';
  return (
    <Tag {...(onClick ? { type: 'button', onClick, 'aria-pressed': pressed } : {})}
         className={`w-full rounded-xl border border-gray-200 bg-white px-3 py-4 text-center text-gray-600 transition-[box-shadow,transform] duration-150 ${strong && value !== 0 ? 'border-gray-900' : ''}
           ${onClick ? 'cursor-pointer hover:-translate-y-0.5 hover:shadow-md motion-reduce:hover:translate-y-0' : ''} ${pressed ? 'shadow-[inset_0_-3px_0_currentColor]' : ''}`}>
      {Icon && <Icon className="w-4 h-4 mx-auto mb-1 opacity-80" />}
      <span className={`block font-display text-4xl font-bold tabular-nums ${ink}`}>{value}</span>
      <span className="text-sm">{label}</span>
    </Tag>
  );
}
