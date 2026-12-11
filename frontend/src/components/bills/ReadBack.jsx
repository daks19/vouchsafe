import React, { useState } from 'react';
import { CheckCircle2, FileCheck2, Smartphone } from 'lucide-react';
import { confirmReadback, getReadback, sendReadback } from '../../api';
import { LANGUAGE, htmlLang } from '../../status';

// Before the CA files: the owner reads, in their own language, what is being prepared in their name.
export default function ReadBack({ busy, act, demo = true }) {
  const [rb, setRb] = useState(null);
  const open = () => act(async () => setRb(await getReadback()));
  const btn = 'inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-semibold disabled:opacity-50';

  return (
    <div className="card p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-semibold text-gray-900">Read-back before filing</p>
          <p className="text-xs text-gray-500">What the CA is preparing, for the owner to check in their language. Every figure is computed, not written by the AI.</p>
        </div>
        <button type="button" className={`${btn} border border-gray-300 bg-white text-gray-700 hover:bg-gray-50`} disabled={busy} onClick={open}>
          <FileCheck2 className="w-4 h-4" />{rb ? 'Refresh' : 'Prepare the read-back'}
        </button>
      </div>
      {rb && (
        <div className="space-y-2">
          <p className="text-xs text-gray-500">To the owner · {LANGUAGE[rb.lang] ?? rb.lang}</p>
          <p className="rounded-lg border bg-white p-3 text-sm text-gray-900 whitespace-pre-line" lang={htmlLang(rb.lang)}>{rb.text}</p>
          {rb.text_en && (
            <details className="text-xs text-gray-600">
              <summary className="cursor-pointer">English</summary>
              <p className="mt-1 whitespace-pre-line" lang="en">{rb.text_en}</p>
            </details>
          )}
          {rb.note && <p className="text-xs text-amber-800">{rb.note}</p>}
          {rb.sent
            ? <p className="flex items-center gap-1.5 text-xs text-gray-600"><Smartphone className="w-3.5 h-3.5" />Sent to the owner's phone: {rb.sent}</p>
            : <button type="button" className={`${btn} border border-gray-300 bg-white text-gray-700 hover:bg-gray-50`} disabled={busy}
                      onClick={() => act(async () => setRb(await sendReadback(rb.sha256)))}>
                <Smartphone className="w-4 h-4" />Send to the owner's phone (voice)
              </button>}
          {rb.confirmed
            ? <p className="flex items-center gap-1.5 text-sm font-semibold text-emerald-700"><CheckCircle2 className="w-4 h-4" />Owner confirmed. Ready for CA filing (SIMULATED).</p>
            : <button type="button" className={`${btn} bg-accent-600 text-white hover:bg-accent-700`} disabled={busy}
                      onClick={() => act(async () => setRb(await confirmReadback(rb.sha256)))}>
                <CheckCircle2 className="w-4 h-4" />{demo ? 'Owner confirms (demo)' : 'The owner confirmed'}
              </button>}
        </div>
      )}
    </div>
  );
}
