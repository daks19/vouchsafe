import React, { useState } from 'react';
import { MessageCircle, Send, FileCheck2, Loader2, RotateCw, ShieldAlert, Smartphone, Printer } from 'lucide-react';
import { getHistory, guardTest } from '../api';
import Badge from './ui/Badge';
import Timeline from './Timeline';
import DecisionPanel from './DecisionPanel';
import PhoneChat from './PhoneChat';
import { DOCUMENT, LANGUAGE, STATUS, WORKFLOW, istDate } from '../status';

const H = ({ children }) => <h3 className="text-xs font-bold uppercase tracking-[0.15em] text-gray-500 mb-2">{children}</h3>;

// Stage demo: the AI "changes" one amount; the real number guard blocks it. The case is untouched.
function GuardTest({ caseId, translated }) {
  const [g, setG] = useState(null);
  const [err, setErr] = useState(null);
  const run = () => guardTest(caseId).then((r) => { setErr(null); setG(r); }).catch((e) => setErr(e.message));
  return (
    <div className="space-y-2">
      <button type="button" onClick={run}
              className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-red-300 bg-white px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50">
        <ShieldAlert className="w-3.5 h-3.5" />Demo: what if the AI changed an amount?
      </button>
      {err && <p className="text-xs text-red-700">{err}</p>}
      {g && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900 space-y-1" role="status">
          <p className="font-semibold">{g.blocked ? `Blocked: ${g.fake} is not a figure this case computed (the real one is ${g.real}).` : 'Not blocked.'}</p>
          <p className="text-red-800 whitespace-pre-line [overflow-wrap:anywhere]">{g.text}</p>
          <p>{translated ? 'A translation like this is never sent: the checked English goes instead.' : 'A draft like this never reaches anyone: the agent stops before asking for approval.'} {g.approval_still_valid ? '' : "And the owner's yes wouldn't count: it is tied to the exact text shown."}</p>
        </div>
      )}
    </div>
  );
}

// A phone number in "Name (+91 90000 00015)": the person can send the approved text from their own WhatsApp.
const phoneOf = (to) => { const m = /\+?\d[\d ]{9,}\d/.exec(to ?? ''); return m ? m[0].replace(/\D/g, '') : null; };

// The case's history as a hash chain: anyone holding this fingerprint can tell later whether the history was edited.
function HistoryFingerprint({ caseId, n }) {
  const [h, setH] = useState(null);
  const load = () => getHistory(caseId).then(setH).catch(() => setH(null));
  const save = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(h, null, 1)], { type: 'application/json' }));
    Object.assign(document.createElement('a'), { href: url, download: `history-${caseId.replace(/[^\w-]/g, '_')}.json` }).click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="mt-3 space-y-1 text-xs text-gray-600">
      {h && h.events.length >= n
        ? <p>Fingerprint of this history: <span className="font-mono break-all text-gray-900">{h.fingerprint}</span>.
            Any change to an earlier event changes it. <button type="button" className="no-print underline" onClick={save}>Download the history</button></p>
        : <button type="button" className="no-print underline" onClick={load}>Show the history's fingerprint</button>}
    </div>
  );
}

function Approval({ w, busy, onApprove, onAskOwner, channel, caseId, demo }) {
  const both = w.text_en && w.text_en !== w.text;
  const phone = !demo && w.action === 'message' && phoneOf(w.to);  // never in the demo: its numbers are made up
  const byHand = () => {  // open WhatsApp with the text filled in; the person presses Send there
    window.open(`https://wa.me/${phone}?text=${encodeURIComponent(w.text)}`, '_blank', 'noopener');
    onApprove(true, w.sha256, { by_hand: true });
  };
  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4 space-y-3">
      <p className="text-sm font-semibold text-amber-900">
        {w.action === 'message' ? `Message to ${w.to}` : w.action === 'ca_handoff' ? 'Hand the case to the CA' : `Action: ${w.to}`}
        <span className="font-normal text-amber-800"> · {LANGUAGE[w.lang] ?? w.lang}</span>
      </p>
      <div className={`grid gap-3 ${both ? 'grid-cols-2' : ''}`}>
        <p className="text-sm text-gray-800 whitespace-pre-line [overflow-wrap:anywhere] bg-white rounded-lg p-3 border max-h-72 overflow-y-auto print:max-h-none print:overflow-visible" tabIndex={0} lang={w.lang.slice(0, 2)}>{w.text}</p>
        {both && <p className="text-sm text-gray-600 whitespace-pre-line [overflow-wrap:anywhere] bg-white rounded-lg p-3 border max-h-72 overflow-y-auto print:max-h-none print:overflow-visible" tabIndex={0} lang="en"><span className="block text-xs font-bold text-gray-500 mb-1">ENGLISH</span>{w.text_en}</p>}
      </div>
      {w.note && <p className="text-xs text-amber-800">{w.note}</p>}
      {w.action === 'ca_handoff' && <p className="text-xs text-amber-800">Next, the CA chooses what to do in IMS (for example Keep Pending).</p>}
      <div className="flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={() => onApprove(true, w.sha256)}
                className="inline-flex whitespace-nowrap items-center gap-1.5 rounded-lg bg-accent-600 px-4 py-2 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-50">
          {busy ? <Loader2 className="w-4 h-4 animate-spin motion-reduce:animate-none" aria-hidden="true" /> : <Send className="w-4 h-4" />}{w.approver === 'CA' ? 'Approve as CA' : w.action === 'ca_handoff' ? 'Send to the CA (owner approves)' : demo ? 'Approve as owner (demo)' : 'Approve (the owner agreed)'}
        </button>
        <button type="button" disabled={busy} onClick={() => onApprove(false, w.sha256)}
                className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50">Decline</button>
        {channel === 'telegram' && w.approver !== 'CA' && (
          <button type="button" disabled={busy} onClick={onAskOwner}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50">
            <Smartphone className="w-4 h-4" />Ask the owner on their phone
          </button>
        )}
        {phone && (
          <button type="button" disabled={busy} onClick={byHand}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50">
            <MessageCircle className="w-4 h-4" />Approve and send it yourself on WhatsApp
          </button>
        )}
      </div>
      {demo && <GuardTest key={w.sha256} caseId={caseId} translated={both} />}
    </div>
  );
}

export default function CaseDetail({ detail: d, busy, onApprove, onAskOwner, onDecide, onRetry, channel, demo = true }) {
  const f = d.facts, w = d.waiting, st = STATUS[d.status] ?? { label: d.status, variant: 'neutral' };
  const [tab, setTab] = useState('case');
  const tabs = [['case', 'Overview'], ['audit', `Rules and audit trail (${d.timeline.length})`]];
  const shown = (id) => (tab === id ? 'space-y-5 animate-fade-in-up' : 'space-y-5 hidden print:block');  // print keeps both tabs
  return (
    <div className="space-y-5 animate-fade-in-up" id="case-print">
      {d.workflow === 'W3' && (
        <div className="print-only text-xs text-gray-600">
          <p className="text-base font-bold text-gray-900">Purchase evidence pack · prepared by Vouchsafe for the CA</p>
          <p>Printed {istDate(new Date().toISOString())}. GST portal data is SIMULATED (mock portal, fictional data).</p>
        </div>
      )}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-1">
          <Badge variant="accent" size="xs">{WORKFLOW[d.workflow]?.label}</Badge>
          <Badge variant={st.variant} size="xs" dot>{st.label}</Badge>
          {f.assisted && <Badge variant="info" size="xs">Assisted by {f.assisted}</Badge>}
        </div>
        <h2 className="text-xl font-display font-bold text-gray-900">{f.supplier ?? f.ctin} {f.invoice_no ?? ''}</h2>
        <p className="text-sm text-gray-600">{WORKFLOW[d.workflow]?.issue}{f.invoice_date ? ` · invoice dated ${f.invoice_date.split('-').reverse().join('-')}` : ''}</p>
        {d.outcome && <p className="mt-2 text-sm font-semibold text-emerald-700">{d.outcome}</p>}
      </div>

      <div role="tablist" aria-label="Case sections" className="no-print flex gap-1 border-b border-gray-200">
        {tabs.map(([id, label]) => (
          <button key={id} type="button" role="tab" id={`tab-${id}`} aria-selected={tab === id} aria-controls={`panel-${id}`}
                  onClick={() => setTab(id)}
                  className={`-mb-px border-b-2 px-3 py-2 text-sm font-semibold ${tab === id ? 'border-accent-600 text-accent-700' : 'border-transparent text-gray-500 hover:text-gray-800'}`}>
            {label}
          </button>
        ))}
      </div>

      <div role="tabpanel" id="panel-case" aria-labelledby="tab-case" className={shown('case')}>
        {w?.type === 'approval' && <Approval w={w} busy={busy} onApprove={onApprove} onAskOwner={onAskOwner} channel={channel} caseId={d.case_id} demo={demo} />}
        {w?.type === 'ca_decision' && <DecisionPanel key={w.sha256} waiting={w} busy={busy} onDecide={onDecide} />}
        {w?.type === 'reply' && <p className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-900">Waiting for {w.from} to reply on the phone.</p>}
        {w?.type === 'event' && <p className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-900">Waiting for the supplier to file GSTR-1A. Portal checks so far: {w.checks_done}.</p>}
        {d.status === 'needs_retry' && (
          <button type="button" disabled={busy} onClick={onRetry}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"><RotateCw className="w-4 h-4" />Try again</button>
        )}

        {d.compare && (
          <div>
            <H>Bill vs what the supplier filed</H>
            <table className="w-full text-sm border border-gray-200 rounded-lg overflow-hidden">
              <thead className="bg-gray-50 text-xs text-gray-600">
                <tr><th className="px-3 py-1.5 text-left font-semibold"></th><th className="px-3 py-1.5 text-left font-semibold">Shop's bill</th>
                  <th className="px-3 py-1.5 text-left font-semibold">Supplier filed (GSTR-2B)</th></tr>
              </thead>
              <tbody>
                {d.compare.rows.map((r) => (
                  <tr key={r.label} className="border-t border-gray-100">
                    <th scope="row" className="px-3 py-1.5 text-left font-normal text-gray-600">{r.label}</th>
                    <td className={`px-3 py-1.5 ${r.differs ? 'bg-amber-50 font-semibold text-amber-900' : ''}`}>{r.bill}</td>
                    <td className={`px-3 py-1.5 ${r.differs ? 'bg-amber-50 font-semibold text-amber-900' : ''}`}>
                      {r.filed}{r.differs && <span className="ml-2 text-xs font-normal">(differs)</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-1.5 text-sm text-gray-800">{d.compare.says}</p>
          </div>
        )}

        {d.hold && (
          <p className="rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
            <span className="font-semibold">Payment tip for the owner:</span> hold back {d.hold} (the GST at risk on this bill) from the
            next payment to {f.supplier} until it shows in your GSTR-2B. Pay it once they file. Advice only: Vouchsafe never moves money.
          </p>
        )}
        {d.deadlines?.length > 0 && (
          <ul className="flex flex-wrap gap-2" aria-label="Deadlines">
            {d.deadlines.map((x) => (
              <li key={x.rule} title={`Rule card ${x.rule}`}
                  className={`rounded-lg border px-2.5 py-1 text-xs ${x.days_left < 15 ? 'border-red-300 bg-red-50 text-red-800'
                    : x.days_left < 45 ? 'border-amber-300 bg-amber-50 text-amber-900' : 'border-gray-200 bg-gray-50 text-gray-700'}`}>
                {x.label}: <span className="font-semibold">{x.date.split('-').reverse().join('-')}</span>
                {' '}({x.days_left < 0 ? `${-x.days_left} days ago` : `${x.days_left} days left`})
              </li>
            ))}
          </ul>
        )}
        <PhoneChat detail={d} channel={channel} demo={demo} />

        {d.workflow === 'W3' && d.snapshots.length > 0 && (
          <div>
            <div className="flex items-center justify-between">
              <H>Proof (SIMULATED portal)</H>
              <button type="button" onClick={() => window.print()}
                      className="no-print inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50">
                <Printer className="w-3.5 h-3.5" />Print / save as PDF
              </button>
            </div>
            <table className="w-full text-xs">
              <thead className="text-gray-400"><tr><th className="text-left">Invoice</th><th className="text-left">GSTR-2B</th><th className="text-left">Observed</th><th className="text-left">Snapshot</th></tr></thead>
              <tbody>
                {d.snapshots.map((s) => (
                  <tr key={s.sha256} className="border-t border-gray-100">
                    <td className="py-1">{s.invoice_no}</td>
                    <td>{s.gstr2b_period.slice(0, 2)}-{s.gstr2b_period.slice(2)}: {s.in_gstr2b ? 'reported' : 'not reported'}</td>
                    <td>{istDate(s.taken_at)}</td>
                    <td className="font-mono">{s.sha256.slice(0, 12)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-xs text-gray-500 mt-1">Status on the purchase date: not available (no snapshot was taken then).</p>
            {w?.missing?.length > 0 && <p className="text-xs text-gray-600 mt-1"><FileCheck2 className="w-3.5 h-3.5 inline mr-1" />Missing: {w.missing.map((k) => DOCUMENT[k] ?? k).join(', ')}</p>}
          </div>
        )}

      </div>

      <div role="tabpanel" id="panel-audit" aria-labelledby="tab-audit" className={shown('audit')}>
        <div>
          <H>Rules applied</H>
          <ul className="space-y-1 text-xs text-gray-600">
            {d.rules.map((r) => <li key={r.id}><span className="font-mono text-accent-700">{r.id}</span> {r.title}<br /><span className="text-gray-400">{r.citations[0]}</span></li>)}
          </ul>
        </div>

        <div>
          <H>Audit trail</H>
          <Timeline items={d.timeline} />
          <HistoryFingerprint caseId={d.case_id} n={d.timeline.length} />
        </div>
      </div>
    </div>
  );
}
