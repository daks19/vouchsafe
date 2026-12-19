import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, MessageCircle, Send, Loader2, RefreshCw, RotateCw, ShieldAlert, Smartphone, Printer, CheckCircle2, Circle } from 'lucide-react';
import { clientPageHref, getHistory, guardTest } from '../../api';
import Timeline from './Timeline';
import DecisionPanel from './DecisionPanel';
import PhoneChat from './PhoneChat';
import LiveRegion from '../ui/LiveRegion';
import Journey from './Journey';
import { BTN, READ_AS, amountOf, daysAway, dmy, historyLine, issueOf, nameOf, nextStep, sourceOf } from './caseWords';
import { DOCUMENT, LANGUAGE, STATUS, TURN, WORKFLOW, istDate, istTime, htmlLang } from '../../status';

const H = ({ children, id }) => <h3 id={id} className="mb-2 font-display text-base font-bold text-gray-900">{children}</h3>;

// The next-step card's colour says whose move it is: amber only when it needs someone on this page.
const TONE = {
  you: 'border-amber-300 bg-amber-50 text-amber-950',
  others: 'border-gray-200 bg-gray-50 text-gray-900',
  problem: 'border-red-300 bg-red-50 text-red-900',
  done: 'border-gray-200 bg-white text-gray-900',
};

// The stamp's colour follows the status words: green when settled, blue while others have it, red while it needs a person.
const STAMP = { resolved: 'stamp-done', declined: 'stamp-wait', waiting_reply: 'stamp-wait', waiting_supplier: 'stamp-wait' };

// Stage demo: the AI "changes" one amount; the real number guard blocks it. The case is untouched.
function GuardTest({ caseId, translated, lang }) {
  const [g, setG] = useState(null);
  const [err, setErr] = useState(null);
  const run = () => guardTest(caseId).then((r) => { setErr(null); setG(r); }).catch((e) => setErr(e.message));
  return (
    <div className="space-y-2">
      <button type="button" onClick={run}
              className="inline-flex min-h-8 items-center gap-1.5 text-sm text-gray-600 underline decoration-gray-400 underline-offset-2 hover:text-gray-900">
        <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />Demo: what if the AI changed an amount?
      </button>
      {err && <p className="text-xs text-red-700">{err}</p>}
      {g && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900 space-y-1" role="status">
          {g.blocked && <p aria-hidden="true" className="float-right"><span className="stamp stamp-in">Blocked</span></p>}
          <p className="font-semibold">{g.blocked ? `Blocked: ${g.fake} is not a figure this case computed (the real one is ${g.real}).` : 'Not blocked.'}</p>
          <p className="text-red-800 whitespace-pre-line [overflow-wrap:anywhere]" lang={htmlLang(translated ? lang : 'en-IN')}>{g.text}</p>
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
            Any change to an earlier event changes it. <button type="button" className="no-print underline min-h-6" onClick={save}>Download the history</button></p>
        : <button type="button" className="no-print underline min-h-6" onClick={load}>Show the history's fingerprint</button>}
    </div>
  );
}

// What is being approved, and the buttons. The label of the first button is what the demo guide points at.
function Approval({ w, also, can, busy, onApprove, onAskOwner, channel, caseId, demo, guided }) {
  const phone = can && !demo && w.action === 'message' && phoneOf(w.to);  // never in the demo: its numbers are made up
  const byHand = () => {  // open WhatsApp with the text filled in; the person presses Send there
    window.open(`https://wa.me/${phone}?text=${encodeURIComponent(w.text)}`, '_blank', 'noopener');
    onApprove(true, w.sha256, { by_hand: true });
  };
  return (
    <div className="space-y-3">
      <p className="text-sm font-semibold">
        {w.action === 'message' ? `Message to ${nameOf(w.to)}` : w.action === 'ca_handoff' ? 'Note handing the case to the CA' : `Action: ${w.to}`}
        <span className="font-normal"> · {LANGUAGE[w.lang] ?? w.lang}</span>
      </p>
      {also?.length > 0 && <p className="text-sm font-semibold">This one message also covers {also.join(', ')}. Your answer applies to all of them, and it is sent once.</p>}
      <div className="slip-wrap"><div className="slip">
        <p className="text-base leading-[1.8] whitespace-pre-line [overflow-wrap:anywhere] max-h-72 overflow-y-auto print:max-h-none print:overflow-visible"
           tabIndex={0} aria-label="Exact text being approved" lang={htmlLang(w.lang)}>{w.text}</p>
      </div></div>
      {can && <div className="sticky bottom-0 z-10 flex flex-wrap gap-2 bg-amber-50 py-1 max-[639px]:bottom-[4.5rem] pb-[max(0.25rem,env(safe-area-inset-bottom))] print:static">
        <button type="button" disabled={busy} onClick={() => onApprove(true, w.sha256)} className={`${BTN.primary} whitespace-nowrap`}>
          {busy ? <Loader2 className="w-4 h-4 animate-spin motion-reduce:animate-none" aria-hidden="true" /> : <Send className="w-4 h-4" aria-hidden="true" />}{w.approver === 'CA' ? 'Approve as CA' : w.action === 'ca_handoff' ? 'Send to the CA (owner approves)' : w.action === 'ims_pending' ? 'Approve Pending in IMS' : demo ? 'Approve as owner' : 'Approve (the owner agreed)'}
        </button>
        <button type="button" disabled={busy} onClick={() => onApprove(false, w.sha256)} className={BTN.secondary}>Decline</button>
        {channel === 'telegram' && w.approver !== 'CA' && (
          <button type="button" disabled={busy} onClick={onAskOwner} className={BTN.secondary}>
            <Smartphone className="w-4 h-4" aria-hidden="true" />Ask the owner on their phone
          </button>
        )}
        {phone && (
          <button type="button" disabled={busy} onClick={byHand} className={BTN.secondary}>
            <MessageCircle className="w-4 h-4" aria-hidden="true" />Approve and send it yourself on WhatsApp
          </button>
        )}
      </div>}
      {can && demo && <GuardTest key={w.sha256} caseId={caseId} translated={Boolean(w.text_en && w.text_en !== w.text)} lang={w.lang} />}
    </div>
  );
}

// Three different things, kept apart: what the person said, how Vouchsafe read it, and what the CA chose.
function Said({ d }) {
  const t = d.timeline;
  const i = t.map((e) => e.kind).findLastIndex((k) => k === 'shop.replied' || k === 'supplier.replied');
  if (i < 0) return null;
  const e = t[i], shop = e.kind === 'shop.replied';
  const read = t.slice(i + 1).find((x) => x.kind === 'reply.understood')?.summary;
  const decided = t.findLast((x) => x.kind === 'ca.decided');
  const who = shop ? nameOf(d.facts.receiver ?? d.facts.to) ?? 'The shop' : d.facts.supplier;
  const row = 'grid gap-x-3 py-2 sm:grid-cols-[9rem_minmax(0,1fr)]';
  return (
    <section aria-labelledby="said-h">
      <h3 id="said-h" className="folder-tab">{who} said{d.voice_replies.includes(e.summary) ? ' (voice note, written out)'
        : t.slice(i + 1).some((x) => x.summary?.startsWith('Reply typed in by')) ? ' (typed in on this page)' : ''}</h3>
      <div className="folder"><div className="rounded-md bg-white px-4 py-3">
      <blockquote className="text-2xl font-bold leading-relaxed text-gray-900 [overflow-wrap:anywhere]" lang={htmlLang(d.outbox.at(-1)?.lang)}>{e.summary}</blockquote>
      <dl className="mt-2 divide-y divide-gray-100 text-sm">
        <div className={row}><dt className="text-gray-600">Vouchsafe read it as</dt>
          <dd className="font-semibold text-gray-900">{!shop ? 'Not read by AI: kept for the CA' : read ? READ_AS[read] ?? read : 'Not read yet'}</dd></div>
        <div className={row}><dt className="text-gray-600">CA's decision</dt>
          <dd className="font-semibold text-gray-900">{decided ? historyLine(decided, d.facts).replace('CA chose: ', '') : 'Not made yet. A reply alone never rejects an invoice.'}</dd></div>
      </dl>
      </div></div>
    </section>
  );
}

export default function CaseDetail({ detail: d, busy, onApprove, onAskOwner, onDecide, onRetry, onCheck, channel, demo = true, guided = false, nextHref = null, controls = null, safeguards = null }) {
  const f = d.facts, w = d.waiting, step = nextStep(d), amount = amountOf(f);
  const soonest = d.deadlines?.length ? [...d.deadlines].sort((a, b) => a.days_left - b.days_left)[0] : null;
  const history = d.timeline.map((e) => ({ at: e.at, text: historyLine(e, f), source: sourceOf(e) })).filter((x) => x.text);

  // After any change (an action here, or a reply arriving by phone), say what happened and who moves next.
  // If the button that was pressed is gone, focus goes to the next step's heading rather than the top of the page.
  const [said, setSaid] = useState('');
  const seen = useRef({ events: d.timeline, status: d.status });
  const nextRef = useRef(null);
  useEffect(() => {
    const was = seen.current;
    seen.current = { events: d.timeline, status: d.status };
    if (was.events.length === d.timeline.length && was.status === d.status) return;
    // New case events can arrive before the existing dashboard notes in the merged history.
    const previous = new Map();
    for (const event of was.events) {
      const key = JSON.stringify(event);
      previous.set(key, (previous.get(key) ?? 0) + 1);
    }
    const fresh = d.timeline.filter((event) => {
      const key = JSON.stringify(event);
      const count = previous.get(key) ?? 0;
      if (count === 0) return true;
      previous.set(key, count - 1);
      return false;
    }).map((e) => historyLine(e, f)).filter(Boolean);
    setSaid(`${[...fresh, `Now: ${step.who}`].join('. ')}.`);
    const a = document.activeElement;
    if (!a || a === document.body || !a.isConnected || a.disabled) nextRef.current?.focus();
  }, [d.timeline.length, d.status]); // eslint-disable-line react-hooks/exhaustive-deps

  // The evidence print keeps everything, including what sits behind "Details".
  useEffect(() => {
    const open = () => document.querySelectorAll('#case-print details').forEach((x) => { x.open = true; });
    window.addEventListener('beforeprint', open);
    return () => window.removeEventListener('beforeprint', open);
  }, []);

  return (
    <div className="space-y-5 animate-fade-in-up" id="case-print">
      <LiveRegion text={said} />
      {d.workflow === 'W3' && (
        <div className="print-only text-xs text-gray-600">
          <p className="text-base font-bold text-gray-900">Purchase evidence pack · prepared by Vouchsafe for the CA</p>
          <p>Printed {istDate(new Date().toISOString())}. GST portal data is SIMULATED (mock portal, fictional data).</p>
        </div>
      )}

      <div className="desk space-y-3">
        <h2 className="font-display text-2xl font-bold leading-snug text-gray-900">{issueOf(d)}</h2>
        {/* the invoice, drawn the same way wherever it goes: its number top left */}
        <div className="slip-wrap">
          <div className="slip slip-tight">
            <p className="flex min-h-8 flex-wrap items-center justify-between gap-x-3">
              <span className="flex flex-wrap items-baseline gap-x-2">
                <span className="font-mono text-base font-bold text-accent-700">{f.invoice_no ?? `GSTIN ${f.ctin}`}</span>
                <span className="text-xs text-gray-600">{WORKFLOW[d.workflow]?.label ?? d.workflow}{f.assisted && ` · assisted by ${f.assisted}`}</span>
              </span>
              {/* while a draft waits, the approval panel below says so; a second stamp would only repeat it */}
              {w?.type !== 'approval' && <span key={d.status} className={`stamp stamp-in ${STAMP[d.status] ?? ''}`}>{STATUS[d.status]?.label ?? d.status}</span>}
            </p>
            <p className="rule-dashed mt-1 flex flex-wrap items-baseline justify-between gap-x-3 pt-1">
              <span className="font-display text-lg font-bold">{f.supplier ?? f.ctin}</span>
              {f.invoice_date && <span className="text-sm text-gray-600">dated {dmy(f.invoice_date)}</span>}
            </p>
            <div className="flex flex-wrap items-baseline justify-between gap-x-4">
              <p className="text-base font-semibold tabular-nums">{amount}</p>
              <p className="no-print flex flex-wrap gap-x-3 text-sm">{f.invoice_no && ['W1', 'W2'].includes(d.workflow) && <a className="font-semibold text-accent-700 underline" href={clientPageHref('reconcile', { row: f.invoice_no, case: d.case_id })}>Compare in reconciliation</a>}
                <a className="font-semibold text-accent-700 underline" href={clientPageHref('trace', { case: d.case_id })}>Trace this bill</a>
                {f.ctin && f.tax && d.workflow !== 'W4' && <a className="font-semibold text-accent-700 underline" href={`#notices?case=${encodeURIComponent(d.case_id)}`}>Check 37A for this bill</a>}</p>
            </div>
          </div>
        </div>
        {soonest && <p className="text-sm text-gray-700">{soonest.label}: <span className="font-semibold">{dmy(soonest.date)}</span>{' '}
          ({daysAway(soonest.days_left)})</p>}
      </div>

      <Journey detail={d} />

      <Said d={d} />

      <section aria-labelledby="next-step" className={`rounded-xl border p-4 space-y-3 ${TONE[step.tone]}`}>
        <h3 id="next-step" ref={nextRef} tabIndex={-1} className={`flex items-center gap-2 text-lg font-bold focus:outline-none focus-visible:outline-2 focus-visible:outline-accent-600 ${w?.type === 'ca_decision' ? 'no-print' : ''}`}>
          {TURN[step.turn] && React.createElement(TURN[step.turn].icon, { className: 'h-5 w-5 shrink-0', 'aria-hidden': 'true' })}{step.who}
        </h3>
        {step.blocked && <p className="flex items-center gap-1.5 text-sm font-semibold text-red-800"><AlertTriangle aria-hidden="true" className="h-4 w-4" />Blocked: {step.blocked}</p>}
        {step.why && !step.blocked && <p className={`text-sm ${w?.type === 'ca_decision' ? 'no-print' : ''}`}>{step.why}</p>}
        {step.tone === 'done' && (
          <div className="animate-pop space-y-2 text-sm">
            <p className="flex flex-wrap items-center gap-1.5 font-semibold">{React.createElement(STATUS[d.status]?.icon ?? CheckCircle2, { className: 'h-4 w-4', 'aria-hidden': 'true' })}{d.status === 'declined' ? 'Nothing was sent: ' : 'Recorded for '}{f.invoice_no ? `${f.invoice_no}, ` : ''}{f.supplier}</p>
            <p className="flex flex-wrap gap-x-4 gap-y-1">
              <a className="font-semibold text-accent-700 underline" href={`#audit?case=${encodeURIComponent(d.case_id)}`}>See {f.invoice_no ?? 'this case'} in the audit trail</a>
              {d.workflow === 'W3' && <button type="button" className="font-semibold text-accent-700 underline" onClick={() => window.print()}>Print the evidence pack</button>}
                <a className={`${BTN.primary} no-underline`} href={nextHref ?? clientPageHref('return-pack')}>
                  {nextHref ? 'Next case that needs you' : 'Open return pack'}
                </a>
            </p>
          </div>
        )}
        {w?.type === 'approval' && <Approval w={w} also={d.also} can={d.can_approve !== false} busy={busy} onApprove={onApprove} onAskOwner={onAskOwner} channel={channel} caseId={d.case_id} demo={demo} guided={guided} />}
        {w?.type === 'ca_decision' && d.can_approve !== false && <DecisionPanel key={w.sha256} waiting={w} busy={busy} onDecide={onDecide} />}
        {w?.type === 'event' && onCheck && (
          <button type="button" disabled={busy} onClick={onCheck} className={BTN.primary}><RefreshCw className="w-4 h-4" aria-hidden="true" />Check again</button>
        )}
        {controls}
        {step.tone === 'others' && nextHref && !guided && <a className="no-print inline-flex min-h-9 items-center font-semibold text-accent-700 underline" href={nextHref}>Next case that needs you</a>}
        {d.status === 'needs_retry' && (
          <button type="button" disabled={busy} onClick={onRetry} className={BTN.primary}><RotateCw className="w-4 h-4" aria-hidden="true" />Try again</button>
        )}
      </section>

      {safeguards}

      {d.compare && (
        <div>
          <H>Bill vs what the supplier filed</H>
          <table className="w-full text-sm border border-gray-200 rounded-lg overflow-hidden">
            <thead className="bg-gray-50 text-xs text-gray-700">
              <tr><td className="px-3 py-1.5"></td><th scope="col" className="px-3 py-1.5 text-left font-semibold">Shop's bill</th>
                <th scope="col" className="px-3 py-1.5 text-left font-semibold">Supplier filed (GSTR-2B)</th></tr>
            </thead>
            <tbody>
              {d.compare.rows.map((r) => (
                <tr key={r.label} className="border-t border-gray-100">
                  <th scope="row" className="px-3 py-1.5 text-left font-normal text-gray-700">{r.label}</th>
                  <td className={`px-3 py-1.5 tabular-nums ${r.differs ? 'bg-amber-50 font-semibold text-amber-900' : ''}`}>{r.bill}</td>
                  <td className={`px-3 py-1.5 tabular-nums ${r.differs ? 'bg-amber-50 font-semibold text-amber-900' : ''}`}>
                    {r.filed}{r.differs && <span className="ml-2 text-xs font-normal">(differs)</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-1.5 text-sm text-gray-800">{d.compare.says}</p>
        </div>
      )}

      <PhoneChat detail={d} channel={channel} />

      {d.workflow === 'W3' && d.snapshots.length > 0 && (
        <div>
          <div className="flex items-center justify-between">
            <H>Proof (SIMULATED portal)</H>
            <button type="button" className={`no-print ${BTN.secondary}`}
                    onClick={() => { document.querySelectorAll('#case-print details').forEach((x) => { x.open = true; }); window.print(); }}>
              <Printer className="w-4 h-4" aria-hidden="true" />Print / save as PDF
            </button>
          </div>
          <table className="w-full text-xs">
            <thead className="text-gray-600"><tr><th className="text-left">Invoice</th><th className="text-left">GSTR-2B</th><th className="text-left">Observed</th><th className="text-left">Snapshot</th></tr></thead>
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
          <p className="text-xs text-gray-600 mt-1">Status on the purchase date: not available (no snapshot was taken then).</p>
          {d.evidence?.length > 0 && (
            <div className="mt-3">
              <H>Evidence checklist</H>
              <ul className="text-sm divide-y divide-gray-100 rounded-lg border border-gray-200">
                {d.evidence.map((e) => {
                  const all = e.have === e.of, none = e.have === 0;
                  const Icon = all ? CheckCircle2 : Circle;
                  return (
                    <li key={e.doc} className="flex items-center gap-2 px-3 py-1.5">
                      <Icon className={`w-4 h-4 shrink-0 ${all ? 'text-green-600' : none ? 'text-gray-500' : 'text-amber-700'}`} aria-hidden="true" />
                      <span className="flex-1">{DOCUMENT[e.doc] ?? e.doc}
                        {!e.named_in_judgment && <span className="text-xs text-gray-500"> (also worth having)</span>}</span>
                      <span className={`text-xs ${all ? 'text-green-700' : none ? 'text-gray-600' : 'text-amber-800'}`}>
                        {all ? `Have (${e.of} of ${e.of})` : none ? 'Not found yet' : `Have ${e.have} of ${e.of}`}
                      </span>
                    </li>
                  );
                })}
              </ul>
              <p className="text-xs text-gray-600 mt-1">Para 103(vi) names these as examples, not a fixed list; the CA judges whether the proof is enough.</p>
            </div>
          )}
        </div>
      )}

      <details className="group rounded-xl border border-gray-200 print:border-0">
        <summary className="no-print cursor-pointer select-none px-4 py-2.5 min-h-10 text-sm font-semibold text-gray-800 hover:bg-gray-50 rounded-xl">
          History, deadlines, rules and exact texts
        </summary>
        <div className="space-y-5 px-4 pb-4 pt-2">
          <section aria-labelledby="case-history">
        <H id="case-history">What happened</H>
        <ol className="space-y-1 text-sm text-gray-800">
          {history.map((x, i) => (
            <li key={i} className="flex gap-3">
              <time className="shrink-0 font-mono text-xs leading-5 text-gray-600" dateTime={x.at} title="Indian time (IST)">{istTime(x.at).slice(0, 5)}</time>
              <span className={`shrink-0 self-start rounded px-1.5 text-xs font-semibold leading-5 ${x.source[1]}`}>{x.source[0]}</span>
              <span className="[overflow-wrap:anywhere]">{x.text}</span>
            </li>
          ))}
        </ol>
      </section>

      {d.deadlines?.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label="Deadlines">
          {d.deadlines.map((x) => (
            <li key={x.rule}
                className={`rounded-lg border px-2.5 py-1 text-xs ${x.days_left < 15 ? 'border-red-300 bg-red-50 text-red-800'
                  : x.days_left < 45 ? 'border-amber-300 bg-amber-50 text-amber-900' : 'border-gray-200 bg-gray-50 text-gray-700'}`}>
              {x.label}: <span className="font-semibold">{dmy(x.date)}</span>
              {' '}({daysAway(x.days_left)})
            </li>
          ))}
        </ul>
      )}

          {w?.text_en && w.text_en !== w.text && (
            <div><H>The same message in English</H>
              <p className="text-sm text-gray-800 whitespace-pre-line [overflow-wrap:anywhere]" lang="en">{w.text_en}</p></div>
          )}
          {w?.note && <p className="text-xs text-gray-700">{w.note}</p>}
          {w?.sha256 && <p className="text-xs text-gray-700">An approval counts only for this exact text: <span className="font-mono break-all">{w.sha256}</span></p>}
          {d.hold && (
            <p className="text-sm text-gray-800">
              <span className="font-semibold">Payment tip for the owner:</span> hold back {d.hold} (the GST at risk on this bill) from the
              next payment to {f.supplier} until it shows in your GSTR-2B. Pay it once they file. Advice only: Vouchsafe never moves money.
            </p>
          )}
          <div>
            <H>Rules applied</H>
            <ul className="space-y-1 text-xs text-gray-700">
              {d.rules.map((r) => <li key={r.id}><span className="font-mono text-accent-700">{r.id}</span> {r.title}<br /><span className="text-gray-600">{r.citations[0]}</span></li>)}
            </ul>
          </div>
          <div>
            <H>Audit trail</H>
            <Timeline items={d.timeline} />
            <HistoryFingerprint caseId={d.case_id} n={d.timeline.length} />
          </div>
        </div>
      </details>
    </div>
  );
}
