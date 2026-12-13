import React, { useState } from 'react';
import { post } from '../../api';
import { dmy, money } from '../../pages/shared';

const field = 'mt-1 block w-full rounded-lg border border-gray-400 px-2 py-1.5 text-base';

// Rent to an unregistered landlord: the shop pays GST on reverse charge and writes its own invoice. The CA prints the draft.
export default function RcmRent() {
  const [f, setF] = useState({ landlord: '', address: '', rent: '', paid_on: '', same_state: true, landlord_registered: false });
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });
  const run = (e) => {
    e.preventDefault();
    setError(null);
    post('/api/rcm/rent', f).then(setOut).catch((x) => { setOut(null); setError(x.message); });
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
      <p className="text-sm text-gray-700">The shop pays 18% GST on this rent in cash (reverse charge) and writes a self-invoice within 30 days. The same tax is claimed as input credit in the same GSTR-3B.</p>
      <form onSubmit={run} className="card grid gap-3 p-4 sm:grid-cols-2">
        <label className="text-sm font-semibold text-gray-900">Landlord's name<input className={field} value={f.landlord} maxLength={120} onChange={set('landlord')} /></label>
        <label className="text-sm font-semibold text-gray-900">Landlord's address<input className={field} value={f.address} maxLength={120} onChange={set('address')} /></label>
        <label className="text-sm font-semibold text-gray-900">Rent for the month (₹)<input className={field} required inputMode="decimal" value={f.rent} onChange={set('rent')} /></label>
        <label className="text-sm font-semibold text-gray-900">Paid on<input className={field} required type="date" value={f.paid_on} onChange={set('paid_on')} /></label>
        <label className="flex items-center gap-2 text-sm text-gray-900"><input type="checkbox" checked={f.same_state} onChange={set('same_state')} />The property is in the shop's state</label>
        <label className="flex items-center gap-2 text-sm text-gray-900"><input type="checkbox" checked={f.landlord_registered} onChange={set('landlord_registered')} />The landlord has a GSTIN</label>
        <button type="submit" className="min-h-10 rounded-lg bg-accent-800 px-4 font-semibold text-white sm:col-span-2 sm:w-fit">Work it out</button>
      </form>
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
          <p>{inv.description}. SAC {inv.sac}. Rent {money(inv.taxable)}. GST at {inv.rate}%: CGST {money(inv.cgst)}, SGST {money(inv.sgst)}, IGST {money(inv.igst)}. Total tax {money(inv.tax)}. Reverse charge: {inv.reverse_charge}.</p>
          <p className="text-gray-700">{inv.note}</p>
        </article>
      )}
    </section>
  );
}
