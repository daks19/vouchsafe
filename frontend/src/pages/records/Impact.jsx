import React, { useState } from 'react';
import { Page, useData } from '../shared';

function Assume({ label, value, set }) {
  return (
    <label className="block text-sm text-gray-800">{label}
      <input type="number" min="0" inputMode="numeric" value={value} onChange={(e) => set(e.target.value)}
             className="mt-1 block w-28 rounded-lg border border-gray-400 px-2 py-1 tabular-nums" />
    </label>
  );
}

export function Impact() {
  const { data, error, failed, loading, load } = useData('/api/impact');
  const [cases, setCases] = useState('');
  const [byHand, setByHand] = useState('20');
  const [withUs, setWithUs] = useState('5');
  const n = cases === '' ? data?.cases ?? 0 : Number(cases);
  const minutes = n * (Number(byHand) - Number(withUs));  // negative when Vouchsafe would take longer: shown, not hidden
  return (
    <Page title="Impact" sub="What Vouchsafe did for this month, counted from the cases. Each figure says how it was counted." error={error} failed={failed} retry={load}>
      {loading && <p className="text-sm text-gray-600">Loading…</p>}
      {data && (
        <>
          <p className={`rounded-lg px-3 py-2 text-sm font-semibold ${data.real ? 'bg-emerald-50 text-emerald-800' : 'bg-amber-50 text-amber-900'}`}>
            Source: {data.source} (period {data.period.slice(0, 2)}-{data.period.slice(2)}).
          </p>
          <section aria-labelledby="measured">
            <h2 id="measured" className="mb-2 font-bold text-gray-900">Counted</h2>
            <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {data.rows.map((r) => (
                <li key={r.label} className="card p-4">
                  <p className="text-xs font-semibold text-gray-600">{r.label}</p>
                  <p className="font-display text-2xl font-bold tabular-nums text-gray-900">{r.value}</p>
                  <p className="mt-1 text-xs text-gray-600">{r.method} Sample: {r.n}.</p>
                </li>
              ))}
            </ul>
          </section>
          <section className="card p-4" aria-labelledby="field">
            <h2 id="field" className="font-bold text-gray-900">With a real CA</h2>
            <p className="text-sm text-gray-700">Not measured yet. The field run times one CA working a real client's month the usual way and with Vouchsafe; those minutes go here, with the number of cases they cover.</p>
          </section>
          <section className="card space-y-3 p-4" aria-labelledby="estimate">
            <h2 id="estimate" className="font-bold text-gray-900">Estimate: time saved</h2>
            <p className="text-sm text-gray-700">An estimate from the numbers below, not a measurement. Change them to match your practice.</p>
            <div className="flex flex-wrap gap-4">
              <Assume label="Cases a month" value={cases === '' ? String(data.cases) : cases} set={setCases} />
              <Assume label="Minutes per case today" value={byHand} set={setByHand} />
              <Assume label="Minutes per case with Vouchsafe" value={withUs} set={setWithUs} />
            </div>
            <p className="text-sm text-gray-900" aria-live="polite">
              {minutes >= 0
                ? <><span className="font-display text-2xl font-bold tabular-nums">{(minutes / 60).toFixed(1)} hours</span> saved a month</>
                : <><span className="font-display text-2xl font-bold tabular-nums">{-minutes} minutes</span> more a month, under these numbers</>}
              <span className="text-gray-600"> = {n} cases × ({byHand || 0} − {withUs || 0}) minutes{minutes >= 0 && " ÷ 60"}</span>
            </p>
          </section>
        </>
      )}
    </Page>
  );
}
