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

export default function StatTile({ value, label, tone = 'neutral', icon: Icon, strong = false }) {
  const classes = TONES[tone];
  return (
    <div className={`rounded-xl py-2 px-2 text-center ${classes} ${strong ? 'border-2 border-amber-400' : 'border'}`}>
      {Icon && <Icon className="w-4 h-4 mx-auto mb-1 opacity-80" />}
      <span className={`font-display font-bold block tabular-nums ${strong ? 'text-4xl' : 'text-2xl'}`}>{value}</span>
      <span className="text-xs font-semibold">{label}</span>
    </div>
  );
}
