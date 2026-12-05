import React, { useState } from 'react';
import { ClipboardList, Clock, Printer } from 'lucide-react';
import { getImsList } from '../api';

const dd = (iso) => iso?.split('-').reverse().join('-');

// Bills Vouchsafe is not chasing yet, each with the reason (the supplier isn't late, or it's another month's bill).
export function NotChased({ rows }) {
  if (!rows?.length) return null;
  return (
    <details className="card px-5 py-3 text-sm">
      <summary className="cursor-pointer font-semibold text-gray-900">
        <Clock aria-hidden="true" className="mr-1.5 inline h-4 w-4 text-gray-500" />Not chased yet: {rows.length} {rows.length === 1 ? 'bill' : 'bills'}
      </summary>
      <ul className="mt-2 divide-y divide-gray-100">
        {rows.map((r) => (
          <li key={r.bill_id} className="py-2">
            <p className="font-medium text-gray-900">{r.supplier} {r.invoice_no} <span className="font-normal text-gray-500">· {dd(r.invoice_date)}</span></p>
            <p className="text-gray-600">{r.why}</p>
          </li>
        ))}
      </ul>
    </details>
  );
}

// What to do on the real GST portal's IMS page: Vouchsafe only prepares the list; a person applies it.
export function ImsList({ busy, act }) {
  const [list, setList] = useState(null);
  const printList = () => {  // the page prints only the open case unless asked for this list
    document.body.classList.add('print-ims');
    window.addEventListener('afterprint', () => document.body.classList.remove('print-ims'), { once: true });
    window.print();
  };
  const btn = 'inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50';
  return (
    <div className="card p-5 space-y-3" id="ims-list">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-semibold text-gray-900">IMS list for the GST portal</p>
          <p className="text-xs text-gray-500">Invoices kept Pending or decided by the CA, to apply on the portal by hand.</p>
        </div>
        <span className="flex gap-2">
          {list?.rows.length > 0 && <button type="button" className={`${btn} no-print`} onClick={printList}><Printer className="w-4 h-4" />Print</button>}
          <button type="button" className={`${btn} no-print`} disabled={busy} onClick={() => act(async () => setList(await getImsList()))}>
            <ClipboardList className="w-4 h-4" />{list ? 'Refresh' : 'Show the list'}
          </button>
        </span>
      </div>
      {list && (list.rows.length === 0
        ? <p className="text-sm text-gray-600">Nothing to apply yet.</p>
        : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs text-gray-500">
                <th className="py-1 pr-3 font-semibold">Supplier</th><th className="py-1 pr-3 font-semibold">Invoice</th>
                <th className="py-1 pr-3 font-semibold">Value</th><th className="py-1 pr-3 font-semibold">IMS action</th>
                <th className="py-1 font-semibold">Claim by (s.16(4))</th>
              </tr></thead>
              <tbody className="divide-y divide-gray-100">
                {list.rows.map((r) => (
                  <tr key={`${r.case_id}-${r.decided_at}`}>
                    <td className="py-1.5 pr-3">{r.supplier}<span className="block font-mono text-xs text-gray-500">{r.gstin}</span></td>
                    <td className="py-1.5 pr-3">{r.invoice_no}<span className="block text-xs text-gray-500">{dd(r.invoice_date)}</span></td>
                    <td className="py-1.5 pr-3 tabular-nums">{r.value ?? '—'}</td>
                    <td className="py-1.5 pr-3 font-semibold">{r.action}</td>
                    <td className="py-1.5">{dd(r.claim_by) ?? '—'}{r.days_left != null && <span className="block text-xs text-gray-500">{r.days_left} days left</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-xs text-gray-500">{list.note}</p>
          </div>
        ))}
    </div>
  );
}
