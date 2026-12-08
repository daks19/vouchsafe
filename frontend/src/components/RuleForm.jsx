import React, { useState } from 'react';
import { post } from '../api';

// A form built from a rule card's own examples, with the answer and its citation. The server does the working out.
const words = (k) => k.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase());
const kind = (v) => (typeof v === 'boolean' ? 'checkbox' : /^\d{4}-\d\d-\d\d$/.test(v) ? 'date' : /^\d{4}-\d\d-\d\dT/.test(v) ? 'datetime-local' : 'text');

export default function RuleForm({ rule }) {
  const shape = Object.assign({}, ...[...rule.examples].reverse().map((e) => e.inputs));  // every input any example uses
  const [values, setValues] = useState({});
  const [on, setOn] = useState(null);
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const set = (k, v) => { setValues((x) => ({ ...x, [k]: v })); setOut(null); };
  const run = async (e) => {
    e.preventDefault();
    const inputs = Object.fromEntries(Object.entries(values).filter(([, v]) => v !== ''));
    try { setOut(await post(`/api/rules/${rule.id}`, { inputs, on })); setError(null); } catch (x) { setError(x.message); setOut(null); }
  };

  return (
    <form onSubmit={run} className="card space-y-3 p-4">
      <h2 className="text-lg font-bold text-gray-900">{rule.title}</h2>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Try an example">
        {rule.examples.map((x) => (
          <button key={x.name} type="button" className="min-h-8 rounded-full border border-gray-400 px-3 text-sm text-gray-800 hover:bg-gray-50"
                  onClick={() => { setValues(x.inputs); setOn(x.as_of); setOut(null); }}>Try: {x.name}</button>
        ))}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {Object.entries(shape).map(([k, sample]) => (kind(sample) === 'checkbox'
          ? <label key={k} className="flex min-h-8 items-center gap-2 text-sm text-gray-800"><input type="checkbox" className="h-6 w-6" checked={values[k] === true} onChange={(e) => set(k, e.target.checked)} />{words(k)}</label>
          : <label key={k} className="block text-sm font-semibold text-gray-800">{words(k)}
              <input type={kind(sample)} className="form-input-base mt-1 w-full" value={values[k] ?? ''} onChange={(e) => set(k, e.target.value)} />
            </label>))}
      </div>
      <button type="submit" className="min-h-10 rounded-lg bg-accent-600 px-4 text-sm font-semibold text-white hover:bg-accent-700">Work it out</button>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div role="status">
        {out && (
          <div className="space-y-1 rounded-lg border border-gray-300 p-3 text-sm text-gray-900">
            <p className="font-semibold">{out.explanation}</p>
            {Object.entries(out.value).map(([k, v]) => <p key={k}>{words(k)}: <b>{Array.isArray(v) ? v.join(', ') : String(v)}</b></p>)}
            <p className="text-gray-600">{out.citations.join(' · ')}</p>
            {out.verify && <p className="text-amber-800">A CA still has to confirm this rule.</p>}
          </div>
        )}
      </div>
      <p className="text-xs text-gray-600">A calculation from a rule card, not legal advice.</p>
    </form>
  );
}
