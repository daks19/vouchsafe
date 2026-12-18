import React, { useEffect, useId, useState } from 'react';
import { getStress, pressStress } from '../../api';
import { stressLines } from './stressLines';

// Each available scenario comes from the demo case's current step.
export default function StressTest({ detail, busy, act }) {
  const heading = useId();
  const [options, setOptions] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(null);
  const { case_id: caseId, status, timeline } = detail;
  const step = `${caseId}|${status}|${timeline?.length}`;
  const current = options?.step === step && options.attempt === attempt ? options : null;

  useEffect(() => {
    let active = true;
    getStress(caseId).then(({ buttons }) => {
      if (active) setOptions({ step, attempt, buttons });
    }).catch((error) => {
      if (active) setOptions({ step, attempt, error: error.message });
    });
    return () => { active = false; };
  }, [caseId, step, attempt]);

  if (current?.buttons?.length === 0 && !result) return null;
  const press = (button) => {
    setResult(null);
    setRunning(button.label);
    return act(async () => {
      try {
        const response = await pressStress(caseId, button.id);
        setResult({ label: button.label, outcome: response.lines.recovered, lines: stressLines(response) });
      } finally {
        setRunning(null);
      }
    });
  };

  return (
    <section aria-labelledby={heading} className="space-y-3 rounded-xl border border-gray-300 bg-gray-50/60 p-4">
      <div>
        <h3 id={heading} className="font-display text-base font-bold text-gray-900">Test case safeguards</h3>
        <p className="mt-1 text-sm text-gray-700">Tests can change this sample case and add an audit entry. Any messages from a test are simulated.</p>
      </div>
      {!current && <p role="status" className="text-sm text-gray-600">Checking available tests…</p>}
      {current?.error && <p role="alert" className="flex flex-wrap items-center gap-2 text-sm text-red-800">
        Could not load tests. {current.error}
        <button type="button" onClick={() => setAttempt(attempt + 1)} className="font-semibold underline">Try again</button>
      </p>}
      {current?.buttons?.length > 0 && <ul className="grid gap-2 sm:grid-cols-2">
        {current.buttons.map((button) => (
          <li key={button.id} className="rounded-lg border border-gray-200 bg-white px-3 py-2">
            <button type="button" disabled={busy || running !== null} onClick={() => press(button)}
                    aria-describedby={`${heading}-${button.id}`}
                    className="min-h-8 rounded px-1 text-left text-sm font-semibold text-accent-800 underline decoration-gray-300 underline-offset-4 hover:decoration-current disabled:opacity-50">
              {button.label}
            </button>
            <p id={`${heading}-${button.id}`} className="text-xs leading-relaxed text-gray-700">{button.what}</p>
          </li>
        ))}
      </ul>}
      <div aria-live="polite" aria-atomic="true">
        {running && <p className="text-sm text-gray-700">Running {running}…</p>}
        {!running && result && <div className="space-y-2 rounded-lg border border-accent-200 bg-white p-3 text-sm text-gray-800">
          <p className="font-semibold text-gray-900">{result.label} · Simulated result</p>
          <p>{result.outcome}</p>
          <details>
            <summary className="cursor-pointer font-semibold text-accent-800">Test and audit details</summary>
            <dl className="mt-2 space-y-2">
              {result.lines.filter((line) => line.title !== 'Recovered' && line.text).map((line) => (
                <div key={line.title}><dt className="font-semibold">{line.title}</dt><dd>{line.text}</dd></div>
              ))}
            </dl>
          </details>
        </div>}
      </div>
    </section>
  );
}
