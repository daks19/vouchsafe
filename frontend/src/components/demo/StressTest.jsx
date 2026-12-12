import React, { useEffect, useState } from 'react';
import { Zap } from 'lucide-react';
import { getStress, pressStress } from '../../api';
import { stressLines } from './stressLines';

// Demo only: make one thing go wrong on this case (SIMULATED) and show what caught it. Only faults that could
// happen at the case's current step are offered.
export default function StressTest({ detail, busy, act }) {
  const [buttons, setButtons] = useState([]);
  const [lines, setLines] = useState(null);
  const step = `${detail.status}|${detail.timeline?.length}`;
  useEffect(() => { getStress(detail.case_id).then((r) => setButtons(r.buttons)).catch(() => setButtons([])); }, [detail.case_id, step]);
  if (!buttons.length && !lines) return null;
  const btn = 'inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50';
  const press = (b) => act(async () => { setLines(stressLines(await pressStress(detail.case_id, b.id))); return `Simulated: ${b.label}`; });
  return (
    <div className="rounded-xl border border-dashed border-gray-300 p-3 space-y-2">
      <p className="text-xs font-bold uppercase tracking-[0.15em] text-gray-500">Try to break it (simulated)</p>
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Make one thing go wrong on this case">
        {buttons.map((b) => <button key={b.id} type="button" className={btn} disabled={busy} title={b.what} onClick={() => press(b)}><Zap className="w-3.5 h-3.5" aria-hidden="true" />{b.label}</button>)}
      </div>
      {lines && (
        <dl className="rounded-lg bg-gray-50 p-3 text-sm text-gray-800 space-y-1" aria-live="polite">
          {lines.map((l) => <div key={l.title}><dt className="inline font-semibold">{l.title}: </dt><dd className="inline">{l.text}</dd></div>)}
        </dl>
      )}
    </div>
  );
}
