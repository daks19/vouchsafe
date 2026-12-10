import React, { useEffect, useState } from 'react';
import { BadgeCheck, X } from 'lucide-react';
import { getProof } from '../../api';

const TONE = { Real: 'text-emerald-700', 'Real on Telegram': 'text-emerald-700', Simulated: 'text-amber-800',
               'Simulated on stage': 'text-amber-800', Never: 'text-gray-900' };

// What anyone can check for themselves: the rules and their worked examples, accuracy, and what is simulated.
export default function Proof({ onClose }) {
  const [p, setP] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => { getProof().then(setP).catch((e) => setError(e.message)); }, []);
  const pct = (a, b) => (b ? `${Math.round((100 * a) / b)}%` : '—');
  return (
    <div role="dialog" aria-modal="true" aria-labelledby="proof-title" className="fixed inset-0 z-40 overflow-y-auto bg-black/30 p-4 sm:p-8">
      <div className="card mx-auto max-w-3xl p-6 space-y-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="proof-title" className="text-xl font-display font-bold text-gray-900">How to check Vouchsafe's claims</h2>
            <p className="text-sm text-gray-600">Everything here comes from the code and its tests, not from a slide.</p>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-gray-600 hover:bg-gray-100" aria-label="Close"><X className="w-5 h-5" /></button>
        </div>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        {p && (
          <>
            <section className="space-y-2">
              <h3 className="font-semibold text-gray-900">Real or simulated</h3>
              <table className="w-full text-sm">
                <tbody className="divide-y divide-gray-100">
                  {p.real_or_not.map((r) => (
                    <tr key={r.part}>
                      <td className="py-1.5 pr-3 font-medium text-gray-900">{r.part}</td>
                      <td className={`py-1.5 pr-3 font-semibold whitespace-nowrap ${TONE[r.status] ?? ''}`}>{r.status}</td>
                      <td className="py-1.5 text-gray-600">{r.how}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <section className="space-y-2">
              <h3 className="font-semibold text-gray-900">Bill reading</h3>
              {Object.keys(p.accuracy).length === 0
                ? <p className="text-sm text-gray-600">Last published run: {p.published}</p>
                : Object.entries(p.accuracy).map(([name, a]) => (
                  <p key={name} className="text-sm text-gray-700">
                    <b>{name === 'hard' ? 'Harder photos' : 'Standard photos'}:</b> {a.bills} bills, fields right {pct(a.fields_right, a.fields)};
                    wrong reads the checks stopped: {a.caught}; <b>silent errors: {a.silent_errors} of {a.bills}</b>
                    {a.baseline_silent_errors != null && <> (a plain one-prompt reader with no checks: {a.baseline_silent_errors} of {a.bills})</>}.
                  </p>
                ))}
              <p className="text-xs text-gray-500">A silent error is a wrong field that nothing stopped. Every bill is fictional.</p>
            </section>
            <section className="space-y-2">
              <h3 className="font-semibold text-gray-900">Rule cards: {p.cards.length} rules, {p.examples} worked examples, each run as a test</h3>
              <ul className="grid gap-1 text-sm sm:grid-cols-2">
                {p.cards.map((c) => (
                  <li key={c.id} className="flex items-start gap-1.5">
                    <BadgeCheck aria-hidden="true" className="mt-0.5 w-4 h-4 shrink-0 text-accent-600" />
                    <span><span className="font-mono text-xs">{c.id}</span> · {c.versions} {c.versions === 1 ? 'version' : 'versions'}, {c.examples} examples
                      {c.to_verify && <span className="text-amber-800"> · to check against the primary text</span>}</span>
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}
      </div>
    </div>
  );
}
