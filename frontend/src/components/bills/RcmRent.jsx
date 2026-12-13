import React, { useState } from 'react';
import { post } from '../../api';
import { dmy, money } from '../../pages/shared';

const field = 'mt-1 block w-full rounded-lg border border-gray-400 px-2 py-1.5 text-base';

// Rent to an unregistered landlord: the shop pays GST on reverse charge and writes its own invoice. The CA prints the draft.
export default function RcmRent() {
  const [f, setF] = useState({ landlord: '', address: '', rent: '', received_on: '', paid_on: '', invoice_issued_on: '',
    supplier_state: '', property_state: '', ordinary_rent: false, landlord_registered: '' });
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => {
    setOut(null);
    setError(null);
    setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });
  };
  const run = (e) => {
    e.preventDefault();
    setError(null);
    setOut(null);
    setBusy(true);
    post('/api/rcm/rent', { ...f, paid_on: f.paid_on || null, invoice_issued_on: f.invoice_issued_on || null,
      landlord_registered: f.landlord_registered === 'registered' }).then(setOut)
      .catch((x) => setError(x.message)).finally(() => setBusy(false));
  };
  const print = () => {
    document.body.classList.add('print-rcm');
    window.addEventListener('afterprint', () => document.body.classList.remove('print-rcm'), { once: true });
    window.print();
  };
  const v = out?.result.value, inv = out?.self_invoice;
  return (
    <section aria-labelledby="rcm" className="space-y-3">
      <h2 id="rcm" className="font-bold text-gray-900">Rent paid to an unregistered landlord</h2>
      <p className="text-sm text-gray-700">Check ordinary taxable commercial rent under entry 5AB. Use the legal supplier location and the property state. Confirm the service receipt date for the rental period. Any input credit needs separate review.</p>
      <form onSubmit={run}><fieldset disabled={busy} className="card grid gap-3 p-4 sm:grid-cols-2">
        <label className="text-sm font-semibold text-gray-900">Landlord's name<input className={field} value={f.landlord} maxLength={120} onChange={set('landlord')} /></label>
        <label className="text-sm font-semibold text-gray-900">Landlord's address<input className={field} value={f.address} maxLength={120} onChange={set('address')} /></label>
        <label className="text-sm font-semibold text-gray-900">Rent for the month (₹)<input className={field} required inputMode="decimal" value={f.rent} onChange={set('rent')} /></label>
        <label className="text-sm font-semibold text-gray-900">Service received on<input className={field} required type="date" value={f.received_on} onChange={set('received_on')} /></label>
        <label className="text-sm font-semibold text-gray-900">Payment date (earlier of book entry and bank debit, if paid)<input className={field} type="date" value={f.paid_on} onChange={set('paid_on')} /></label>
        <label className="text-sm font-semibold text-gray-900">Self-invoice issued on (if issued)<input className={field} type="date" value={f.invoice_issued_on} onChange={set('invoice_issued_on')} /></label>
        <label className="text-sm font-semibold text-gray-900">Landlord GST registration
          <select required className={field} value={f.landlord_registered} onChange={set('landlord_registered')}>
            <option value="">Choose status</option><option value="unregistered">Unregistered</option><option value="registered">Registered</option>
          </select>
        </label>
        {f.landlord_registered === 'unregistered' && <>
          {[['supplier_state', 'Supplier location'], ['property_state', 'Property location']].map(([key, label]) => (
            <label key={key} className="text-sm font-semibold text-gray-900">{label} · two-digit GST state code
              <input className={field} inputMode="numeric" pattern="[0-9]{2}" maxLength={2} value={f[key]} onChange={set(key)} placeholder="Leave blank if uncertain" />
            </label>
          ))}
          <label className="flex items-center gap-2 text-sm text-gray-900 sm:col-span-2"><input type="checkbox" checked={f.ordinary_rent} onChange={set('ordinary_rent')} />I confirm ordinary taxable domestic shop rent, with no government landlord, SEZ or special treatment.</label>
        </>}
        <button type="submit" className="min-h-10 rounded-lg bg-accent-800 px-4 font-semibold text-white sm:col-span-2 sm:w-fit">{busy ? 'Checking…' : 'Work it out'}</button>
      </fieldset></form>
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {v && (
        <div className="card space-y-2 p-4 no-print">
          <p className="text-gray-900">{out.result.explanation}</p>
          {v.applies && (
            <table className="text-sm tabular-nums"><tbody>
              {[['CGST', v.cgst], ['SGST', v.sgst], ['IGST', v.igst], ['Total', v.tax]].map(([k, x]) => (
                <tr key={k}><td className="pr-6 text-gray-700">{k}</td><td className="text-right font-semibold text-gray-900">{money(x)}</td></tr>))}
            </tbody></table>)}
          {inv && <button type="button" onClick={print} className="min-h-10 rounded-lg border border-gray-400 bg-white px-4 font-semibold text-gray-900">Print the self-invoice draft</button>}
        </div>
      )}
      {inv && (
        <article id="rcm-invoice" className="card space-y-1 p-4 text-sm text-gray-900">
          <h3 className="font-display text-lg font-bold">{inv.title}</h3>
          <p className="text-gray-700">{inv.law}. Issue by {dmy(inv.issue_by)}. Number: {inv.number}.</p>
          <p><strong>Recipient (the shop):</strong> {inv.buyer.name} ({inv.buyer.legal_name}), GSTIN {inv.buyer.gstin}</p>
          <p><strong>Supplier (landlord):</strong> {inv.supplier.name}, {inv.supplier.address}. GSTIN: {inv.supplier.gstin}</p>
          <p>Service received {dmy(inv.received_on)}. Supplier state {inv.supplier_state}. Property state {inv.property_state}.</p>
          <p>{inv.description}. SAC {inv.sac}. Rent {money(inv.taxable)}. GST at {inv.rate}%: CGST {money(inv.cgst)}, SGST {money(inv.sgst)}, IGST {money(inv.igst)}. Total tax {money(inv.tax)}. Reverse charge: {inv.reverse_charge}.</p>
          <p className="text-gray-700">{inv.note}</p>
        </article>
      )}
    </section>
  );
}
