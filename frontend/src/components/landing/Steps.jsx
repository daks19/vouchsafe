import React, { useEffect, useRef, useState } from 'react';
import { Check, X } from 'lucide-react';
import { getBillRead } from '../../api';
import { money as rupees } from '../../pages/shared';
import { NAMES, day, tag } from './Landing';
import { CHOICE, DOCUMENT } from '../../status';

// Steps 1 to 5 of the new landing, for whichever bill the visitor follows. Everything shown comes from the app:
// the case's own records, rule cards, draft, number guard and approval hash; the photo read is a recorded AI reply.

const still = () => typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
const card = 'rounded-2xl border border-gray-300 bg-white p-5';
const ghost = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-gray-400 bg-white px-4 font-semibold hover:bg-gray-50';

function Record({ title, rows, empty }) {
  return (
    <div className="min-w-0">
      <p className="text-xs font-semibold uppercase tracking-wider text-gray-600">{title}</p>
      {rows ? (
        <dl className="mt-2 divide-y divide-gray-200 text-sm">
          {rows.map(([k, v]) => <div key={k} className="flex justify-between gap-3 py-1.5"><dt className="text-gray-600">{k}</dt><dd className="text-right font-semibold tabular-nums">{v}</dd></div>)}
        </dl>
      ) : <p className="mt-2 rounded-lg border border-dashed border-gray-400 px-3 py-4 text-sm text-gray-600">{empty}</p>}
    </div>
  );
}

// What the two sides hold for this bill: the shop's books and the GST portal.
function sides(b) {
  if (b.kind === 'W1') return [
    { title: "Shop's books", empty: 'No bill for this invoice' },
    { title: 'GSTR-2B (simulated)', rows: [['Invoice', b.invoice_no], ['Supplier', b.supplier], ['Date', day(b.invoice_date)], ['GST', rupees(b.tax)]] },
  ];
  if (b.kind === 'W2') return [
    { title: "Shop's books", rows: [['Invoice', b.invoice_no], ['Supplier', b.supplier], ['Taxable', rupees(b.taxable)], ['GST', rupees(b.amount)]] },
    { title: 'GSTR-2B (simulated)', empty: b.problem === 'missing_in_2b' ? 'Not reported by the supplier' : 'Reported differently' },
  ];
  return [
    { title: "Shop's books", rows: b.bills.map((n) => ['Bill', n]) },
    { title: 'GST portal: registration (simulated)', rows: [['Supplier', b.supplier], ['Status', 'Cancelled'], ['From', day(b.effective_from)]] },
  ];
}

export function ReadStep({ b }) {
  const [read, setRead] = useState(null);  // the recorded fields
  const [shown, setShown] = useState(0);   // how many have appeared
  const [failed, setFailed] = useState(false);
  const go = () => getBillRead().then((r) => {
    setRead(r.fields);
    if (still()) { setShown(r.fields.length); return; }
    r.fields.forEach((_, i) => setTimeout(() => setShown(i + 1), 160 * (i + 1)));
  }).catch(() => setFailed(true));
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <div className={card}>
        <p className="font-semibold">What Vouchsafe reads for this bill</p>
        <div className="mt-4 grid gap-5 sm:grid-cols-2">{sides(b).map((s) => <Record key={s.title} {...s} />)}</div>
      </div>
      <div className={card}>
        <p className="font-semibold">When the shop sends a photo</p>
        <div className="mt-4 grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)] gap-4 sm:grid-cols-[minmax(0,11rem)_minmax(0,1fr)]">
          <img src="/landing/sample-bill.webp" width="580" height="730" loading="lazy" alt="A sample bill photo from Nandi Hardware (fictional)" className="h-auto w-full rounded-md" />
          <div className="min-w-0">
            {read ? (
              <dl className="text-sm" aria-live="polite">
                {read.slice(0, shown).map((f) => (
                  <div key={f.label} className="border-b border-gray-200 py-1 motion-safe:animate-[fade-in-up_300ms_ease-out]">
                    <dt className="text-xs text-gray-600">{f.label}</dt><dd className="font-semibold [overflow-wrap:anywhere]">{f.value}</dd>
                  </div>
                ))}
              </dl>
            ) : <button type="button" onClick={go} className={ghost}>Read this bill</button>}
            {failed && <p role="alert" className="mt-2 text-sm">The reading could not be loaded. Try again.</p>}
          </div>
        </div>
        <p className="mt-4 text-sm text-gray-600">
          The AI's recorded reading of this sample bill. A field it cannot read is left empty and the shop is asked for
          a clearer photo: it never guesses.
        </p>
      </div>
    </div>
  );
}

// The comparison, the gap lit, and the rule cards that judge it.
export function CheckStep({ b }) {
  // [side, all right?, what it shows]: the side that is wrong is lit, with a cross and words, never colour alone
  const rows = {
    W1: [["Shop's books", false, 'No bill'], ['GSTR-2B', true, `GST ${rupees(b.tax)}`]],
    W2: [["Shop's books", true, `GST ${rupees(b.amount)}`], ['GSTR-2B', false, b.problem === 'missing_in_2b' ? 'Not reported' : 'Different']],
    W3: [["Shop's books", true, `${b.bills?.length} bill${b.bills?.length === 1 ? '' : 's'}`], ['Registration', false, `Cancelled from ${day(b.effective_from)}`]],
  }[b.kind];
  return (
    <div className="grid gap-6">
      <div className={`${card} grid gap-3 sm:grid-cols-2`}>
        {rows.map(([side, ok, what]) => (
          <p key={side} className={`flex items-center gap-2 rounded-lg px-3 py-3 text-sm ${ok ? 'bg-accent-50' : 'bg-amber-100 font-semibold text-amber-800'}`}>
            <span className="font-semibold">{side}</span>
            <span className="ml-auto flex items-center gap-1.5">{ok ? <Check className="h-4 w-4" aria-hidden="true" /> : <X className="h-4 w-4" aria-hidden="true" />}{what}</span>
          </p>
        ))}
      </div>
      <div className="grid gap-3">
        <p className="font-semibold">The rule cards behind this case</p>
        {b.rules.map((r) => (
          <div key={r.id} className={card}>
            <p className="font-mono text-sm font-bold text-accent-700">{r.id}</p>
            <p className="mt-1 font-semibold">{r.title}</p>
            <p className="mt-1 text-sm text-gray-600">{r.citation}</p>
          </div>
        ))}
        {b.deadlines.length > 0 && (
          <ul className="text-sm">
            {b.deadlines.map((d) => <li key={d.label}><span className="font-semibold">{day(d.date)}</span> · {d.label} ({d.days_left} days left)</li>)}
          </ul>
        )}
      </div>
    </div>
  );
}

// The words around one figure, whole words only, so a long note shows just the part that matters.
function around(text, figure, words = 8) {
  const at = text.indexOf(figure);
  if (at < 0) return text;
  const before = text.slice(0, at).split(/\s+/), after = text.slice(at + figure.length).split(/\s+/);
  return [before.length > words ? '…' : '', before.slice(-words).join(' '), figure, after.slice(0, words).join(' '), after.length > words ? '…' : ''];
}

const toName = (b) => b.to.split(' (')[0];

export function DraftStep({ b, langs, pick }) {
  const [english, setEnglish] = useState(false);
  const words = english && b.text_en ? b.text_en : b.text;
  return (
    <div className="grid max-w-2xl gap-4">
      {langs ? (
        <label className="flex flex-wrap items-center gap-3 text-sm text-gray-600">The shop reads it in
          <select value={b.lang} onChange={(e) => pick(e.target.value)} className="min-h-11 rounded-full border border-gray-900 bg-white px-4 font-semibold text-gray-900">
            {langs.map((l) => <option key={l} value={l} lang={tag(l)}>{NAMES[l] ?? l}</option>)}
          </select>
        </label>
      ) : b.text_en && b.lang !== 'en-IN' && (
        <div className="flex flex-wrap gap-2" role="group" aria-label="Show the message in">
          {[[false, NAMES[b.lang] ?? b.lang, b.lang], [true, 'English', 'en-IN']].map(([en, label, l]) => (
            <button key={label} type="button" aria-pressed={english === en} onClick={() => setEnglish(en)} lang={tag(l)}
                    className={`min-h-11 rounded-full border px-4 text-sm font-semibold ${english === en ? 'border-accent-800 bg-accent-800 text-white' : 'border-gray-400 bg-white'}`}>{label}</button>
          ))}
        </div>
      )}
      <div className={card}>
        <p className="text-sm text-gray-600">To <span className="font-semibold text-gray-900">{toName(b)}</span>{b.to === 'CA' ? ', with the evidence' : ''}</p>
        <p lang={tag(english ? 'en-IN' : b.lang)} className="mt-2 max-h-80 overflow-auto whitespace-pre-line text-lg leading-[1.8] [overflow-wrap:anywhere]">{words}</p>
        <p className="rule-dashed mt-3 pt-3 text-sm text-gray-600">Waiting for a person's approval. Nothing is sent yet.</p>
      </div>
    </div>
  );
}

export function GuardStep({ b }) {
  const [changed, setChanged] = useState(false);
  const g = b.guard;
  const real = around(b.text, g.real), fake = around(g.text, g.fake);
  const line = (parts, mark) => Array.isArray(parts) ? <>{parts[0]} {parts[1]} {mark}{' '}{parts[3]} {parts[4]}</> : parts;
  return (
    <div className="grid max-w-2xl gap-4">
      <button type="button" aria-pressed={changed} onClick={() => setChanged(!changed)} className={`${ghost} justify-self-start`}>
        {changed ? 'Put the amount back' : 'What if the AI changed the amount?'}
      </button>
      <div className="slip-wrap"><div className="slip">
        <p className="text-xs font-semibold text-gray-600">{changed ? 'Changed by the AI' : 'Approved words'}</p>
        <p lang={tag(b.lang)} className="mt-1 text-base leading-[1.8] [overflow-wrap:anywhere]">
          {changed ? line(fake, <mark className="rounded bg-red-100 px-1 font-bold text-[var(--stamp)]">{g.fake}</mark>) : line(real, <strong>{g.real}</strong>)}
        </p>
        <p role="status" className="rule-dashed mt-3 flex min-h-12 items-center justify-between gap-4 pt-3 text-sm">
          <span>{changed ? `Not sent: ${g.unknown.map((n) => rupees(n)).join(', ')} is not a figure of this case, and the approval no longer matches the words.` : 'Every figure here comes from the books and the portal.'}</span>
          <span key={String(changed)} className="stamp stamp-in shrink-0">{changed ? 'Blocked' : 'Checked'}</span>
        </p>
      </div></div>
      <p className="text-sm text-gray-600">The app's own number check, run on this draft. Nothing in the case changes.</p>
    </div>
  );
}

const HOLD = 600;  // ms: long enough to mean it, short enough not to annoy

export function ApproveStep({ b }) {
  const [state, setState] = useState('idle');  // idle | holding | done
  const timer = useRef(0);
  useEffect(() => () => clearTimeout(timer.current), []);
  const start = () => {
    if (state === 'done') return;
    setState('holding');
    timer.current = setTimeout(() => { setState('done'); navigator.vibrate?.(20); }, HOLD);
  };
  const stop = () => { clearTimeout(timer.current); setState((s) => (s === 'holding' ? 'idle' : s)); };
  const key = (e) => { if ((e.key === 'Enter' || e.key === ' ') && !e.repeat) { e.preventDefault(); start(); } };
  const keyUp = (e) => { if (e.key === 'Enter' || e.key === ' ') stop(); };
  return (
    <div className="grid max-w-2xl gap-4">
      {state !== 'done' ? (
        <button type="button" onPointerDown={start} onPointerUp={stop} onPointerLeave={stop} onPointerCancel={stop} onKeyDown={key} onKeyUp={keyUp}
                onContextMenu={(e) => e.preventDefault()} aria-describedby="hold-help"
                className="relative min-h-14 justify-self-start overflow-hidden rounded-lg bg-accent-800 px-6 font-semibold text-white select-none [touch-action:manipulation]">
          <span aria-hidden="true" className="absolute inset-y-0 left-0 bg-accent-600 motion-safe:transition-[width] motion-safe:ease-linear"
                style={{ width: state === 'holding' ? '100%' : '0%', transitionDuration: state === 'holding' ? `${HOLD}ms` : '0ms' }} />
          <span className="relative">{state === 'holding' ? 'Keep holding…' : `Hold to approve as the ${b.to === 'CA' ? 'owner, for the CA' : 'owner'}`}</span>
        </button>
      ) : (
        <button type="button" onClick={() => setState('idle')} className={`${ghost} justify-self-start`}>Undo</button>
      )}
      <p id="hold-help" className="text-sm text-gray-600">Press and hold, or hold Enter. Approving one exact text is a choice, not a tap.</p>
      <div className="slip-wrap"><div className="slip">
        <p className="text-xs font-semibold text-gray-600">Fingerprint of the exact words (SHA-256)</p>
        <p className="mt-1 break-all font-mono text-sm">{b.sha256}</p>
        <p role="status" className="rule-dashed mt-3 flex min-h-12 items-center justify-between gap-4 pt-3 text-sm">
          <span>{state === 'done' ? 'Approved. Only now would it go out; on this page nothing is sent.' : 'A change to even one letter changes this fingerprint, and the approval no longer counts.'}</span>
          {state === 'done' && <span className="stamp stamp-in shrink-0">Approved</span>}
        </p>
      </div></div>
    </div>
  );
}

// ─── Steps 6 to 9: the case driven to its end in a throwaway copy of the client (the server's `later`) ───

const mark = (ok) => (ok ? <Check className="h-4 w-4 shrink-0" aria-hidden="true" /> : <X className="h-4 w-4 shrink-0" aria-hidden="true" />);

// the supplier's side, as the case recorded it: message sent, the portal checked each day, the bill found
export function SupplierDays({ b }) {
  const shown = b.later.timeline.filter((e) => ['supplier.messaged', 'portal.checked', 'case.closed'].includes(e.kind));
  return (
    <ol className={`${card} grid max-w-2xl gap-3`}>
      {shown.map((e, i) => <li key={i} className="flex gap-3"><span className="font-mono text-sm text-gray-600">{i + 1}.</span><span>{e.summary}</span></li>)}
      <li className="text-sm text-gray-600">From the case's own record, run on a copy. Days pass in the simulation.</li>
    </ol>
  );
}

// no one to ask: what proof the shop has, and what the judgment names that is still missing
export function Evidence({ b }) {
  return (
    <ul className={`${card} grid max-w-2xl gap-2`}>
      {b.evidence.map((d) => (
        <li key={d.doc} className="flex items-center gap-2">
          {mark(d.have === d.of)}<span className="font-semibold">{DOCUMENT[d.doc] ?? d.doc}</span>
          <span className="ml-auto text-sm text-gray-600">{d.have} of {d.of}{d.named_in_judgment ? ' · named in the judgment' : ''}</span>
        </li>
      ))}
    </ul>
  );
}

// The CA's choices, as the real record allows them. Picking one records nothing: on this page nothing changes.
function Choices({ decision }) {
  const [picked, setPicked] = useState(null);
  return (
    <div className="grid max-w-2xl gap-3">
      <p className="font-semibold">The CA's choices for this record</p>
      <div className="flex flex-wrap gap-2" role="group" aria-label="The CA's choices">
        {decision.options.map((o) => (
          <button key={o} type="button" aria-pressed={picked === o} onClick={() => setPicked(o)}
                  className={`min-h-11 rounded-full border px-4 text-sm font-semibold ${picked === o ? 'border-accent-800 bg-accent-800 text-white' : 'border-gray-400 bg-white'}`}>{CHOICE[o] ?? o}</button>
        ))}
      </div>
      {decision.missing.length > 0 && <p className="text-sm text-gray-600">Still missing: {decision.missing.map((k) => DOCUMENT[k] ?? k).join(', ')}.</p>}
      <p role="status" className="text-sm">
        {picked ? `The CA picked “${CHOICE[picked] ?? picked}”. Only this click records it, on the simulated IMS; the CA applies it on the GST portal.`
          : decision.options.includes('reject') ? 'Reject is one of the choices, and only the CA can make it. Vouchsafe never rejects on its own.'
          : 'The CA judges whether the proof is enough.'}
      </p>
    </div>
  );
}

export function DecideStep({ b, face, decision = b.later.decision }) {
  const d = decision;
  return (
    <div className="grid gap-6">
      {face}
      {d ? <Choices decision={d} /> : b.kind === 'W2' && (
        <p className={`${card} flex max-w-2xl items-start gap-2`}>{mark(true)}<span>{b.later.outcome} No decision was needed; had the bill never shown, the case would wait for the CA.</span></p>
      )}
    </div>
  );
}

// the client's GSTR-3B Table 4, from code: what can be claimed, and what is kept out and why (this bill's line lit)
export function PrepareStep({ b, pack }) {
  const g = b.later.gstr3b;
  const mine = b.kind === 'W1' ? 'On the portal, no bill' : 'Held back';
  return (
    <div className="grid max-w-2xl gap-4">
      <div className={card}>
        <p className="text-sm text-gray-600">{b.client} · GSTR-3B Table 4(A)(5), ready for the CA to claim</p>
        <p className="serif mt-1 text-4xl font-bold tabular-nums">{rupees(g.ready)}</p>
        <p className="text-sm text-gray-600">on {g.bills} bills that match GSTR-2B with no open case</p>
        <dl className="mt-4 divide-y divide-gray-200 border-t border-gray-200 text-sm">
          {g.not_in_4a.map((l) => (
            <div key={l.line} className={`grid gap-1 py-2 sm:grid-cols-[1fr_auto] ${l.line === mine ? 'rounded bg-amber-100 px-2' : ''}`}>
              <dt className="font-semibold">{l.line}{l.line === mine ? ' (this bill is here)' : ''}</dt>
              <dd className="font-semibold tabular-nums sm:text-right">{rupees(l.gst)} · {l.bills} bill{l.bills === 1 ? '' : 's'}</dd>
              <dd className="text-gray-600 sm:col-span-2">{l.why}</dd>
            </div>
          ))}
        </dl>
      </div>
      <p className="text-sm text-gray-600">Every figure comes from code, not from the AI.{pack && <> <a href={pack} className="font-semibold text-accent-700 underline">Open the full return pack</a> to print it.</>}</p>
    </div>
  );
}
