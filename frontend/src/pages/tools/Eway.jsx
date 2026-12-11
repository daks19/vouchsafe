import React, { useState } from 'react';
import { post } from '../../api';
import RuleForm from '../../components/ui/RuleForm';
import Badge from '../../components/ui/Badge';
import { CHECK_RESULT, Page, dmy, money, useData } from '../shared';

const TRIP_CHECKS = ['Number: the right number of digits for the date it was made',
  'Invoice age: the invoice is not more than 180 days old', 'Valid for: how long the bill lasts for the distance'];
// A filled-in trip to try the three checks with (fictional numbers).
const SAMPLE_TRIP = { ewb_no: '321009876543', doc_date: '2026-11-15', generate_on: '2026-11-19T10:30', distance_km: '430' };
// Each check's result as pass / fail / check, read from the rule card's value; validity has no pass or fail.
const tripBadge = (name, r) => {
  const ok = name === 'Number' ? r.value.valid_format : name === 'Invoice age' ? r.value.allowed : null;
  if (ok === null) return [r.verify ? 'warning' : 'info', `Until ${dmy(r.value.valid_through_date)}${r.verify ? '; a CA still has to confirm this rule' : ''}`];
  return ok ? ['success', 'Pass'] : ['danger', 'Fail'];
};

function TripCheck() {
  const [v, setV] = useState({ ewb_no: '', doc_date: '', generate_on: '', distance_km: '' });
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const set = (k) => (e) => { setV((x) => ({ ...x, [k]: e.target.value })); setOut(null); };
  const run = async (e) => {
    e.preventDefault();
    try {
      const day = v.generate_on.slice(0, 10);
      const [n, a, t] = await Promise.all([
        post('/api/rules/ewb.number_format', { inputs: { ewb_no: v.ewb_no }, on: day }),
        post('/api/rules/ewb.doc_age', { inputs: { doc_date: v.doc_date, generate_on: day }, on: day }),
        post('/api/rules/ewb.validity', { inputs: { validity_start_at: v.generate_on, distance_km: Number(v.distance_km) }, on: day })]);
      setOut([['Number', n], ['Invoice age', a], ['Valid for', t]]); setError(null);
    } catch (x) { setError(x.message); setOut(null); }
  };
  const field = (k, label, type = 'text') => <label className="block text-sm font-semibold text-gray-800">{label}<input required type={type} inputMode={k === 'distance_km' ? 'numeric' : undefined} className="form-input-base mt-1 w-full" value={v[k]} onChange={set(k)} /></label>;
  return (
    <form onSubmit={run} className="card space-y-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-bold text-gray-900">Is this e-way bill valid for this trip?</h2>
        <button type="button" onClick={() => { setV(SAMPLE_TRIP); setOut(null); setError(null); }} className="min-h-10 rounded-lg border border-gray-300 px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50">Try a sample trip</button>
      </div>
      <ol className="list-decimal space-y-0.5 pl-5 text-sm text-gray-800">{TRIP_CHECKS.map((t) => <li key={t}>{t}</li>)}</ol>
      <div className="grid gap-3 sm:grid-cols-2">
        {field('ewb_no', 'E-way bill number')}{field('doc_date', 'Invoice date', 'date')}
        {field('generate_on', 'E-way bill made on', 'datetime-local')}{field('distance_km', 'Distance (km)')}
      </div>
      <button type="submit" className="min-h-10 rounded-lg bg-accent-600 px-4 text-sm font-semibold text-white hover:bg-accent-700">Check all three</button>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div role="status">{out && <ul className="space-y-1 rounded-lg border border-gray-300 p-3 text-sm text-gray-900">
        {out.map(([name, r]) => { const [tone, word] = tripBadge(name, r);
          return <li key={name} className="grid grid-cols-[4.5rem_minmax(0,1fr)] items-baseline gap-2 [&>:first-child]:justify-self-start"><Badge variant={tone} size="xs">{word}</Badge><span><b>{name}:</b> {r.explanation} <span className="text-gray-600">({r.citations.join(' · ')})</span></span></li>; })}</ul>}</div>
      <p className="text-xs text-gray-600">A calculation from rule cards, not legal advice. The vehicle-number check is under Other e-way checks.</p>
    </form>
  );
}

// Draft an e-way bill from a purchase bill (gstagent/ewaybill.py): checked by rule cards, the number SIMULATED.
const SAMPLE_DRAFT = { hsn: '8413', vehicle_no: 'TN38AB1234', from_pin: '641001', to_pin: '570001', distance_km: '205' };
// A drafted e-way bill as paper, so the CA sees what would travel with the goods. The number is SIMULATED.
function EwaySlip({ out, bill, v }) {
  const row = (label, value) => <div className="flex items-baseline justify-between gap-4 py-1"><dt className="text-sm text-[#5B5443]">{label}</dt><dd className="text-right font-semibold tabular-nums">{value}</dd></div>;
  return (
    <div className="slip-wrap">
      <div className="slip">
        <p className="flex flex-wrap items-baseline justify-between gap-x-3 pb-2">
          <span className="text-xs font-semibold uppercase tracking-[0.12em] text-[#5B5443]">E-way bill, Part A</span>
          <span className="text-xs text-[#5B5443]">Draft · portal simulated</span>
        </p>
        <p className="rule-dashed pt-2 font-mono text-2xl font-bold tracking-wider text-accent-700">{out.number}</p>
        <p className="serif mt-1 text-xl font-bold leading-tight">{bill.supplier}</p>
        <p className="text-sm text-[#5B5443]">Invoice {out.invoice_no} · {money(bill.value)}</p>
        <p className="rule-dashed mt-3 flex items-center gap-2 pt-3 font-mono text-lg font-bold">
          <span>{v.from_pin}</span><span aria-hidden="true" className="h-px flex-1 border-t-2 border-dotted border-[#A89F89]" /><span className="sr-only">to</span><span>{v.to_pin}</span>
        </p>
        <dl className="mt-1">
          {row('Distance', `${v.distance_km} km`)}{row('Vehicle', v.vehicle_no.toUpperCase())}{row('HSN', v.hsn)}
          {out.validity && row('Valid until', `${dmy(out.validity.valid_through_date)}, midnight`)}
        </dl>
        <p className="mt-2 flex min-h-8 justify-end"><span className="stamp stamp-in">Simulated</span></p>
      </div>
    </div>
  );
}

function EwayDraft() {
  const { data, error: loadError } = useData('/api/eway/bills');
  const [v, setV] = useState({ bill_id: '', hsn: '', vehicle_no: '', from_pin: '', to_pin: '', distance_km: '', generate_on: '' });
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const bills = data?.bills ?? [];
  const bill = bills.find((b) => b.bill_id === v.bill_id);
  const set = (k) => (e) => { const x = e.target.value; setOut(null);
    setV((o) => ({ ...o, [k]: x, ...(k === 'bill_id' ? { hsn: bills.find((b) => b.bill_id === x)?.hsn || o.hsn } : {}) })); };
  const run = async (e) => {
    e.preventDefault();
    try { setOut(await post('/api/eway/draft', { ...v, distance_km: Number(v.distance_km), generate_on: v.generate_on || `${data.today}T10:30` })); setError(null); }
    catch (x) { setError(x.message); setOut(null); }
  };
  const download = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([out.json], { type: 'application/json' }));
    a.download = `eway-draft-${out.invoice_no.replace(/[^A-Za-z0-9]+/g, '-')}-SIMULATED.json`; a.click(); URL.revokeObjectURL(a.href);
  };
  const field = (k, label, extra = {}) => <label className="block text-sm font-semibold text-gray-800">{label}<input required name={k} autoComplete="off" spellCheck={false} className="form-input-base mt-1 w-full" value={v[k]} onChange={set(k)} {...extra} /></label>;
  const NEED = { yes: 'needs one', check_state: "check the state's limit", no: 'under ₹50,000' };
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
    <form onSubmit={run} className="card space-y-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-bold text-gray-900">Draft an e-way bill from a bill</h2>
        <button type="button" onClick={() => { setV((o) => ({ ...o, ...SAMPLE_DRAFT, bill_id: o.bill_id || bills[0]?.bill_id || '' })); setOut(null); setError(null); }}
                className="min-h-10 rounded-lg border border-gray-300 px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50">Try a sample trip</button>
      </div>
      <p className="text-sm text-gray-700">For goods held without one: the shop, as the buyer, may make the e-way bill. Every field is checked before a number is shown.</p>
      {loadError && <p role="alert" className="text-sm text-red-700">{loadError}</p>}
      <label className="block text-sm font-semibold text-gray-800">Bill
        <select required className="form-input-base mt-1 w-full" value={v.bill_id} onChange={set('bill_id')}>
          <option value="">Choose a bill (largest first)</option>
          {bills.map((b) => <option key={b.bill_id} value={b.bill_id}>{b.supplier} · {b.invoice_no} · {money(b.value)} · {NEED[b.needed]}</option>)}
        </select></label>
      <div className="grid gap-3 sm:grid-cols-2">
        {field('hsn', 'HSN code (from the bill)', { inputMode: 'numeric' })}{field('vehicle_no', 'Vehicle number', { autoCapitalize: 'characters' })}
        {field('from_pin', 'PIN where the goods start', { inputMode: 'numeric' })}{field('to_pin', 'PIN of the shop', { inputMode: 'numeric' })}
        {field('distance_km', 'Distance (km)', { inputMode: 'numeric' })}
        <label className="block text-sm font-semibold text-gray-800">Make it on<input type="datetime-local" className="form-input-base mt-1 w-full" value={v.generate_on || (data ? `${data.today}T10:30` : '')} onChange={set('generate_on')} /></label>
      </div>
      <button type="submit" disabled={!bill} className="min-h-10 rounded-lg bg-accent-600 px-4 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-50">Check and draft</button>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div role="status">{out && (
        <div className="space-y-3 rounded-lg border border-gray-300 p-3 text-sm text-gray-900">
          <ul className="space-y-1">{out.checks.map((c) => { const [tone, word] = CHECK_RESULT[c.result];
            return <li key={c.check} className="grid grid-cols-[4.5rem_minmax(0,1fr)] items-baseline gap-2 [&>:first-child]:justify-self-start"><Badge variant={tone} size="xs">{word}</Badge><span><b>{c.label}:</b> {c.why} <span className="text-gray-600">({c.rule})</span></span></li>; })}</ul>
          {out.validity && <p><b>Valid until</b> {dmy(out.validity.valid_through_date)} midnight ({out.validity.days} day{out.validity.days > 1 ? 's' : ''}){out.validity.verify && '; a CA still has to confirm this rule'}.</p>}
          {out.ready ? (
            <div className="space-y-2 rounded-lg bg-amber-50 p-3">
              <p className="font-mono text-base font-bold">{out.number} <Badge variant="warning" size="xs">SIMULATED</Badge></p>
              <p className="text-amber-900">{out.simulated}</p>
              <button type="button" onClick={download} className="min-h-10 rounded-lg border border-gray-400 bg-white px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50">Download portal JSON</button>
            </div>
          ) : <p className="font-semibold text-red-800">Fix the failed checks above; no draft until every check passes.</p>}
        </div>)}</div>
    </form>
    <aside className="xl:sticky xl:top-4" aria-label="The draft">
      {out?.ready && bill ? <EwaySlip out={out} bill={bill} v={v} /> : (
        <div className="rounded-2xl border-2 border-dashed border-gray-300 p-6 text-center text-sm text-gray-600">
          <p className="serif text-lg text-gray-800">The draft prints here</p>
          <p className="mt-1">once every check passes. Until then there is no number, even a simulated one.</p>
        </div>
      )}
    </aside>
    </div>
  );
}

export function Eway() {
  const rules = useData('/api/rules');
  return (
    <Page title="E-way bill" sub="Draft one from a bill, check a trip, or open a single rule card." error={rules.error} failed={rules.failed} retry={rules.load}>
      <EwayDraft />
      <TripCheck />
      <details className="card p-4"><summary className="min-h-8 cursor-pointer font-semibold text-gray-900">Other e-way checks</summary>
        <div className="mt-3 space-y-4">{(rules.data?.rules ?? []).filter((r) => r.id.startsWith('ewb.')).map((r) => <RuleForm key={r.id} rule={r} />)}</div></details>
    </Page>
  );
}

// TDS on contract work (transport, repairs, job work): first whether this business deducts at all, then how much.
