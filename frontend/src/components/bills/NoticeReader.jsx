import React, { useState } from 'react';
import { call, post, route, uploadNotice } from '../../api';
import ReadAloud from '../ui/ReadAloud';
import { btn, dmy, money, useData } from '../../pages/shared';

const GSTIN = { true: "Made out to this client's GSTIN.", false: "Made out to another GSTIN: check it is this client's notice.", null: 'GSTIN not read clearly.' };

// Read a notice: the model copies the printed fields; the sums, the reply date and the cover note are worked out here.
export default function NoticeReader() {
  const list = useData('/api/notices');
  const [open, setOpen] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [copied, setCopied] = useState(false);
  const act = async (fn) => {
    setBusy(true);
    setError(null);
    setCopied(false);  // a new notice: its letter isn't copied yet
    try { setOpen(await fn()); await list.load(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const sample = (name) => act(async () => {
    const r = await fetch(route(`/api/notices/samples/${name}`));
    return uploadNotice(new File([await r.blob()], `${name}.png`, { type: 'image/png' }));
  });
  const n = open;
  const r = n?.reply;
  const tone = r?.review ? 'text-amber-900' : r?.days_left != null && r.days_left <= 2 ? 'text-red-700' : 'text-gray-900';
  return (
    <section aria-labelledby="notice-reader" className="space-y-3">
      <h2 id="notice-reader" className="font-bold text-gray-900">Read a notice</h2>
      <p className="text-sm text-gray-700">Upload the notice as a photo or PDF. Vouchsafe copies the printed fields, adds up the amounts, checks the reply date and drafts a covering reply. Nothing is filed.</p>
      <div className="flex flex-wrap items-center gap-2">
        <label className={`${btn} inline-flex cursor-pointer items-center`}>Upload a notice
          <input type="file" className="sr-only" accept="image/png,image/jpeg,image/webp,application/pdf" disabled={busy}
                 onChange={(e) => e.target.files[0] && act(() => uploadNotice(e.target.files[0]))} />
        </label>
        {list.data?.samples.map((x) => <button key={x.name} type="button" disabled={busy} className={btn} onClick={() => sample(x.name)}>Try the sample notice (simulated)</button>)}
        {list.data?.notices.map((x) => <button key={x.id} type="button" className={btn} onClick={() => act(() => call(`/api/notices/${x.id}`))}>{x.form ?? x.id} {x.reference_no ?? ''}{x.ready && ' · ready'}</button>)}
      </div>
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {n && (
        <div className="card space-y-3 p-4">
          <p className="font-display text-xl font-bold text-gray-900">{n.form ?? 'Form not read'}{n.what && <span className="font-sans text-base font-normal text-gray-700"> · {n.what}</span>}</p>
          <p className={`text-base font-semibold ${tone}`}>
            {r.reply_in && !r.review ? <>Reply in {r.reply_in}{r.reply_by ? ` by ${dmy(r.reply_by)}` : ' by the date the notice gives'}
              {r.days_left != null && (r.days_left === 0 ? ' · today' : r.days_left > 0 ? ` · ${r.days_left} days left` : ` · ${-r.days_left} days late`)}</> : r.explanation}
          </p>
          {n.hearing_on && <p className="text-sm font-semibold">Hearing · {dmy(n.hearing_on)} (separate from the reply date)</p>}
          {r.review && <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-950">
            <strong>Reply date needs verification</strong>
            {r.reply_in && <p>Response form · {r.reply_in}</p>}
            {r.stated_by && <p>Printed date · {dmy(r.stated_by)}</p>}
            {r.computed_by && <p>Calculated date · {dmy(r.computed_by)}</p>}
            <p>Check service, hearing dates and any written extension. Use the notice calculator below with verified dates.</p>
          </div>}
          <p className="text-sm text-gray-700">{GSTIN[String(n.gstin_ok)]}</p>
          {n.section && <p className="text-sm text-gray-700">{n.section}</p>}
          {n.heads.length > 0 && (
            <table className="text-sm tabular-nums"><tbody>
              {n.heads.map((h) => <tr key={h.head}><td className="pr-6 text-gray-700">{h.head}</td><td className="text-right text-gray-900">{money(h.amount)}</td></tr>)}
              {n.total && <tr className="border-t border-gray-300"><td className="pr-6 font-semibold">Total printed</td><td className="text-right font-semibold">{money(n.total)}</td></tr>}
            </tbody></table>)}
          <p className={`text-sm font-semibold ${n.adds_up === false ? 'text-red-700' : 'text-gray-900'}`}>{n.adds_up_text}</p>
          {n.unclear.length > 0 && <p className="text-sm text-amber-900">Not read clearly: {n.unclear.join(', ')}.</p>}
          {n.gather.length > 0 && (<div><h3 className="font-semibold text-gray-900">What to gather</h3><ul className="list-disc pl-5 text-sm text-gray-800">{n.gather.map((g) => <li key={g}>{g}</li>)}</ul></div>)}
          {n.voice_text && <details className="rounded-lg border border-gray-200 p-3">
            <summary className="cursor-pointer text-sm font-semibold text-gray-900">Listen to notice explanation</summary>
            <p className="mt-2 mb-3 whitespace-pre-line text-sm text-gray-800">{n.voice_text}</p>
            <ReadAloud key={n.voice_id || n.id} text={n.voice_text} voiceId={n.voice_id} label="Play explanation" />
          </details>}
          <div>
            <h3 className="font-semibold text-gray-900">Covering reply (draft)</h3>
            <pre className="mt-1 whitespace-pre-wrap rounded-lg bg-gray-50 p-3 text-sm text-gray-900">{n.cover}</pre>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <button type="button" className={btn} onClick={() => navigator.clipboard?.writeText(n.cover).then(() => setCopied(true))}>{copied ? 'Copied' : 'Copy'}</button>
              {n.ready ? <p className="text-sm font-semibold text-accent-800">Marked ready by {n.ready.by}.</p>
                : <button type="button" disabled={busy} className="min-h-8 rounded-lg bg-accent-800 px-3 text-sm font-semibold text-white disabled:opacity-50"
                          onClick={() => act(() => post(`/api/notices/${n.id}/ready`, { sha256: n.cover_sha256 }))}>Mark ready to file on the portal</button>}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
