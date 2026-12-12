import React, { useState } from 'react';
import { CHOICE, DOCUMENT } from '../../status';
import { BTN, rupees } from './caseWords';

const HEADS = { igst: 'IGST', cgst: 'CGST', sgst: 'SGST' };

// The CA's decision on a handed-over case. Options come from the server (from the actual IMS record).
export default function DecisionPanel({ waiting, busy, onDecide }) {
  const [note, setNote] = useState('');
  const [reason, setReason] = useState('');
  const [na, setNa] = useState([]);
  const [amounts, setAmounts] = useState({});  // a credit note: the CA's own reduction per tax head
  const note_ = waiting.heads;  // set only on a credit note (W4)
  const toggle = (k) => setNa((x) => (x.includes(k) ? x.filter((y) => y !== k) : [...x, k]));
  const decide = (choice) =>
    onDecide({ choice, note, reason, not_applicable: na, sha256: waiting.sha256, ...(note_ && { amounts }) });
  const label = (c) => (c === 'accept_full' && waiting.tax ? `Record: Accept, reduce by ${rupees(waiting.tax)}` : CHOICE[c] ?? c);
  // one primary button, always a choice that waits: Accept and Reject are never suggested
  const primary = ['pending', 'wait_supplier', 'follow_up', 'collect_proof'].find((c) => waiting.options.includes(c));

  return (
    <div className="space-y-3">
      <details>
        <summary className="min-h-6 cursor-pointer text-sm font-semibold"><span className="print:hidden">Read the case note</span><span className="hidden print:inline">Case note</span></summary>
        <p className="mt-1 text-sm text-gray-800 whitespace-pre-line [overflow-wrap:anywhere]">{waiting.text}</p>
      </details>
      {/* a form, not evidence: on paper its hidden tick boxes read as if every document were "not applicable" */}
      <div className="no-print space-y-3">
      {waiting.record
        ? <p className="text-xs text-gray-700">IMS record {waiting.record.key} ({waiting.record.doc_type}), now: {waiting.record.action} (SIMULATED). Your click records the decision here; apply it on the GST portal yourself.</p>
        : waiting.missing.length === 0 && <p className="text-xs text-gray-700">No IMS record for this bill: the supplier has not reported it, so there is nothing to accept or reject yet.</p>}
      {waiting.missing.length > 0 && (
        <fieldset className="text-sm">
          <legend className="text-xs font-semibold text-gray-600 mb-1">Missing documents. Tick any that do not apply to this purchase:</legend>
          {waiting.missing.map((k) => (
            <label key={k} className="flex min-h-6 items-center gap-2">
              <input type="checkbox" className="h-6 w-6 shrink-0" checked={na.includes(k)} onChange={() => toggle(k)} />
              {DOCUMENT[k] ?? k}: not applicable
            </label>
          ))}
        </fieldset>
      )}
      <label className="block text-xs font-semibold text-gray-600">Note (optional)
        <input className="form-input-base mt-1" value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      {note_ && (
        <fieldset className="text-sm">
          <legend className="text-xs font-semibold text-gray-600 mb-1">For "reduce by another amount": the input credit to reduce, per tax head</legend>
          <div className="flex flex-wrap gap-3">
            {Object.entries(HEADS).filter(([h]) => Number(note_[h])).map(([h, name]) => (
              <label key={h} className="block text-xs font-semibold text-gray-600">{name} (note: {rupees(note_[h])})
                <input className="form-input-base mt-1 w-32" inputMode="decimal" value={amounts[h] ?? ''} placeholder="0"
                       onChange={(e) => setAmounts((a) => ({ ...a, [h]: e.target.value }))} />
              </label>
            ))}
          </div>
        </fieldset>
      )}
      {note_ && (
        <label className="block text-xs font-semibold text-gray-600">Reason (needed for every choice but the full reduction)
          <input className="form-input-base mt-1" value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
      )}
      {!note_ && waiting.options.includes('closed') && (
        <label className="block text-xs font-semibold text-gray-600">Reason (needed to close)
          <input className="form-input-base mt-1" value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
      )}
      </div>
      <div className="no-print flex flex-wrap gap-2 bg-amber-50 py-1 min-[900px]:sticky min-[900px]:bottom-0 min-[900px]:z-10 print:static">
        {waiting.options.map((c) => (
          <button key={c} type="button" disabled={busy} onClick={() => decide(c)}
                  className={c === primary ? BTN.primary : c === 'reject' ? `${BTN.secondary} !border-red-400 !text-red-700` : BTN.secondary}>
            {label(c)}
          </button>
        ))}
      </div>
    </div>
  );
}
