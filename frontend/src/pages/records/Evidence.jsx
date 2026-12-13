import React from 'react';
import { Page, useData } from '../shared';

const RUNS = { standard: 'Clear bill photos', hard: 'Hard bill photos (blur, glare, skew)' };

export function Evidence() {
  const { data, error, failed, loading, load } = useData('/api/evidence');
  const m = data?.matching;
  return (
    <Page title="Evidence" sub="What Vouchsafe measured on fictional data, and what is simulated." error={error} failed={failed} retry={load}>
      {loading && <p className="text-sm text-gray-600">Loading…</p>}
      {data && (
        <>
          <section aria-labelledby="ev-match" className="card space-y-2 p-4">
            <h2 id="ev-match" className="font-bold text-gray-900">Matching</h2>
            {m.checked > 0
              ? <p className="font-display text-2xl font-bold tabular-nums text-gray-900">{m.right} of {m.checked} planted answers found</p>
              : <p className="text-sm text-gray-700">Nothing to count for this client.</p>}
            <p className="text-sm text-gray-600">{m.note}</p>
            {m.checked > 0 && (m.misses.length === 0 ? <p className="text-sm font-semibold text-gray-900">No misses.</p> : (
              <table className="w-full text-sm"><thead><tr className="text-left text-gray-600"><th className="py-1">Item</th><th>Expected</th><th>Got</th><th>Case</th></tr></thead>
                <tbody>{m.misses.map((x) => <tr key={x.item} className="border-t border-gray-100"><td className="py-1">{x.item}</td><td>{x.expected}</td><td>{x.got}</td><td>{x.scenario}</td></tr>)}</tbody></table>
            ))}
          </section>
          <section aria-labelledby="ev-read" className="card space-y-2 p-4">
            <h2 id="ev-read" className="font-bold text-gray-900">Reading bill photos</h2>
            {Object.keys(data.accuracy).length === 0 && <p className="text-sm text-gray-700">No bill-reading run is stored on this machine.</p>}
            {Object.entries(data.accuracy).map(([k, r]) => (
              <p key={k} className="text-sm text-gray-800"><strong>{RUNS[k] ?? k}:</strong> {r.bills} bills, {r.caught} wrong reads caught, {r.silent_errors} slipped through, {r.fields_right} of {r.fields} fields read right.
                {r.baseline_silent_errors != null && <> A plain one-prompt reader on the same photos let {r.baseline_silent_errors} through.</>}</p>
            ))}
          </section>
          <section aria-labelledby="ev-cards" className="card space-y-2 p-4">
            <h2 id="ev-cards" className="font-bold text-gray-900">Rule cards</h2>
            <p className="text-sm text-gray-700">{data.cards.length} cards, {data.examples} worked examples. pytest runs every one.</p>
            <ul className="grid gap-x-6 text-sm text-gray-800 sm:grid-cols-2">
              {data.cards.map((c) => <li key={c.id}>{c.title}{c.to_verify && <span className="text-gray-600"> · to verify by a CA</span>}</li>)}
            </ul>
          </section>
          <section aria-labelledby="ev-real" className="card space-y-2 p-4">
            <h2 id="ev-real" className="font-bold text-gray-900">What is real and what is simulated</h2>
            <table className="w-full text-sm"><tbody>{data.real_or_not.map((r) => (
              <tr key={r.part} className="border-t border-gray-100 align-top"><td className="py-1 pr-3 font-semibold">{r.part}</td><td className="pr-3">{r.status}</td><td className="text-gray-700">{r.how}</td></tr>))}</tbody></table>
          </section>
        </>
      )}
    </Page>
  );
}
