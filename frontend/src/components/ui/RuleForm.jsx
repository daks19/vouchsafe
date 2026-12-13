import React, { useState } from 'react';
import { post } from '../../api';

// A form built from a rule card's own examples, with the answer and its citation. The server does the working out.
// Plain names for the rule cards' fields; anything not listed falls back to its key in words.
const LABELS = {
  fy_start_year: 'Financial year starts in (e.g. 2024)', section: 'Section that applies',
  invoice_present: 'Invoice is with the goods', ewb_present: 'E-way bill is with the goods',
  name_spelling_error_gstin_correct: 'Name misspelt, but GSTIN is right', vehicle_no_ewb: 'Vehicle number on the e-way bill',
  vehicle_no_actual: 'Vehicle number on the truck', covered: 'Minor error only (no detention)', paras: 'Circular paragraphs',
  doc_date: 'Invoice date', generate_on: 'E-way bill made on', allowed: 'Can be made', age_days: 'Invoice age (days)',
  original_generated_at: 'E-way bill made at', expires_at: 'Expires at', now: 'Now', can_extend: 'Can be extended now',
  window_opens: 'Extension window opens', window_closes: 'Extension window closes',
  ewb_no: 'E-way bill number', valid_format: 'Number looks right', expected_digits: 'Digits expected',
  distance_km: 'Distance (km)', odc: 'Over-dimensional cargo', validity_start_at: 'Valid from', days: 'Valid for (days)',
  valid_through_date: 'Valid till',
  itc_2b: 'ITC in GSTR-2B (₹)', itc_3b: 'ITC claimed in GSTR-3B (₹)', would_trigger: 'DRC-01C notice likely',
  excess: 'Excess ITC (₹)', excess_pct: 'Excess (%)',
  days_late: 'Days late', nil_return: 'Nil return', turnover: 'Turnover last year (₹)', cash_tax: 'Tax paid in cash (₹)',
  late_fee: 'Late fee (₹)', interest: 'Interest (₹)',
  invoice_date: 'Invoice date', check_date: 'Check on', supplier_3b_filed_by_cutoff: 'Supplier filed GSTR-3B in time',
  reversal_required: 'Credit must be reversed', supplier_cutoff: "Supplier's cut-off", reverse_by: 'Reverse by',
  days_left: 'Days left',
  holder_type: 'This business is (individual, huf, firm or company)', prior_year_turnover: 'Turnover last year (₹)',
  current_year_projection: 'Turnover expected this year (₹)', income_kind: 'Business or profession',
  must_deduct: 'Must deduct TDS', cliff_warning: 'Close to the limit',
  payee_holder_type: 'Contractor is (individual, huf, firm or company)', bill_base: 'This bill, without GST (₹)',
  aggregate_before: 'Paid to them earlier this year (₹)', tds_base_already: 'Already taxed earlier this year (₹)',
  payee_has_pan: 'Contractor has given a PAN', transporter_exempt: 'Transporter with 10 or fewer trucks, declaration given',
  due_date: 'Original due date', extended_due: 'Verified extended due date (optional)', last_day: 'Estimated limit', past_estimate: 'Past estimated limit', locked: 'Locked in GSTR-3B',
  rent: 'Rent (₹)', paid_on: 'Paid on', landlord_registered: 'Landlord has a GSTIN',
  shop_scheme: 'Shop files as (regular_monthly, regular_qrmp or composition)', same_state: 'Property in the same state',
  applies: 'Reverse charge applies', self_invoice_by: 'Self-invoice by',
  supplier_kind: 'Supplier is (micro, small, medium)', supplier_is_trader: 'Is this supply purely trading?', accepted_on: 'Confirmed acceptance date (or enter delivery history)',
  delivered_on: 'Delivery or service date', objected_on: 'Written objection on', resolved_on: 'Objection resolved on',
  no_written_terms: 'Confirmed no written terms', agreed_due: 'Written due date (instead of days)',
  served_on: 'Verified service date', allowed_days: 'Days specified in ASMT-10', extension_by: 'Verified ASMT-10 extension date',
  calendar_due: 'REG-17 deadline verified against office working days',
  agreed_days: 'Days agreed in writing', pay_by: 'Pay by', late: 'Late',
  form: 'Form (e.g. DRC-01C)', issued_on: 'Notice date', stated_reply_by: 'Reply date printed on the notice', reply_by: 'Reply by',
  known_form: 'Vouchsafe knows this form', reply_in: 'Reply in', what: 'What it is about', gather: 'What to gather',
  tds: 'TDS to deduct (₹)', base: 'Deducted on (₹)', payment_code: 'Payment code',
};
const words = (k) => LABELS[k] ?? k.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase());
const shown = (v) => (v == null ? '—' : typeof v === 'boolean' ? (v ? 'Yes' : 'No') : Array.isArray(v) ? v.join(', ')
  : String(v).replace(/^(\d{4})-(\d\d)-(\d\d)/, '$3-$2-$1'));  // dates as dd-mm-yyyy
const kind = (v) => (typeof v === 'boolean' ? 'checkbox' : /^\d{4}-\d\d-\d\d$/.test(v) ? 'date' : /^\d{4}-\d\d-\d\dT/.test(v) ? 'datetime-local' : 'text');

export default function RuleForm({ rule, prefill = null, checks = null, initial = {}, fold = false }) {
  const shape = Object.assign({}, ...[...rule.examples].reverse().map((e) => e.inputs));  // every input any example uses
  const [values, setValues] = useState(prefill ?? initial);  // a case can fill some fields; they stay visible and editable
  const [on, setOn] = useState(null);
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const set = (k, v) => { setValues((x) => ({ ...x, [k]: v })); setOut(null); };
  const run = async (e) => {
    e.preventDefault();
    const inputs = Object.fromEntries(Object.entries(values).filter(([, v]) => v !== ''));
    try { setOut(await post(`/api/rules/${rule.id}`, { inputs, on })); setError(null); } catch (x) { setError(x.message); setOut(null); }
  };

  const form = (
    <form onSubmit={run} className={fold ? 'mt-3 space-y-3' : 'card space-y-3 p-4'}>
      {!fold && <h2 className="text-lg font-bold text-gray-900">{rule.title}</h2>}
      <div className="flex flex-wrap gap-2" role="group" aria-label="Try an example">
        {rule.examples.map((x) => (
          <button key={x.name} type="button" className="min-h-8 rounded-full border border-gray-400 px-3 text-sm text-gray-800 hover:bg-gray-50"
                  onClick={() => { setValues({ ...initial, ...x.inputs }); setOn(x.as_of); setOut(null); }}>Try: {x.name}</button>
        ))}
      </div>
      {prefill && <p className="text-sm text-gray-700">Filled in from the case. Change anything that is wrong.</p>}
      {checks && <div className="text-sm text-gray-800"><p className="font-semibold">Your CA still checks</p><ul className="list-disc pl-5">{checks.map((c) => <li key={c}>{c}</li>)}</ul></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        {Object.entries(shape).map(([k, sample]) => (k === 'supplier_is_trader'
          ? <label key={k} className="text-sm font-semibold text-gray-800">{words(k)}
              <select className="form-input-base mt-1 w-full" value={values[k] == null ? '' : String(values[k])}
                onChange={(e) => set(k, e.target.value === '' ? null : e.target.value === 'true')}>
                <option value="">Unverified</option><option value="true">Yes</option><option value="false">No</option>
              </select>
            </label>
          : kind(sample) === 'checkbox'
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
            {Object.entries(out.value).map(([k, v]) => <p key={k}>{words(k)}: <b>{shown(v)}</b></p>)}
            <p className="text-gray-600">{out.citations.join(' · ')}</p>
            {out.verify && <p className="text-amber-800">A CA still has to confirm this rule.</p>}
          </div>
        )}
      </div>
      <p className="text-xs text-gray-600">A calculation from a rule card, not legal advice.</p>
    </form>
  );
  return fold ? <details className="card p-4"><summary className="min-h-8 cursor-pointer text-lg font-bold text-gray-900">{rule.title}</summary>{form}</details> : form;
}
