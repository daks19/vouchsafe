import React, { useEffect, useState } from 'react';
import { FileSearch } from 'lucide-react';
import { getBills, getProof } from '../../api';
import { rupees } from '../case/caseWords';
import { NAMES, OPEN_HREF, day, primary, useSample, wrap } from './Landing';
import Proof from './Proof';
import Desk from './Desk';
import Faq from './Faq';
import Tagline from './Tagline';

// The landing at /: pick a bill and watch its case go through the five steps on the desk. It stops at "You": Vouchsafe
// prepares, a person files.

// The three kinds of case, each its own bill and its own story. Who is asked differs; the CA and "You" never do.
const KINDS = {
  W1: { label: 'On the portal, no bill', q: 'Did this order arrive?', stamp: 'No bill at the shop', amount: 'Invoice amount',
        line: 'The GST portal shows a purchase with no bill. We ask the shop; the CA decides.' },
  W2: { label: 'Not on GSTR-2B', q: 'Did the supplier report this bill?', stamp: 'Not on GSTR-2B', amount: 'GST held back',
        line: 'The shop has the bill, but GSTR-2B does not show it, so its GST waits. We ask the supplier; the CA decides.' },
  W3: { label: 'Registration cancelled', q: 'Is this supplier still registered?', stamp: 'Registration cancelled', amount: 'GST at risk',
        line: "The supplier's registration was cancelled from a past date. We keep the evidence; the CA decides." },
};

// The bill the page follows: an invoice, or for a cancelled registration the supplier and the GST at risk.
function Bill({ b }) {
  const k = KINDS[b.kind];
  return (
    <div className="slip-wrap">
      <div className="slip">
        <p className="flex flex-wrap items-baseline justify-between gap-x-3 pb-2">
          <span className="font-mono text-base font-bold text-accent-700">{b.invoice_no ?? 'Supplier'}</span>
          <span className="text-xs text-gray-600">GST portal (simulated)</span>
        </p>
        <p className="serif rule-dashed pt-2 text-2xl font-bold leading-tight">{b.supplier}</p>
        <p className="mt-1 text-sm text-gray-600">
          {b.invoice_date ? `${day(b.invoice_date)}, billed to ${b.client}` : `Cancelled from ${day(b.effective_from)}, supplies ${b.client}`} (fictional)
        </p>
        <p className="rule-dashed mt-3 flex items-baseline justify-between gap-4 pt-3">
          <span className="text-sm">{k.amount}</span>
          <span className="serif text-3xl font-bold tabular-nums">{rupees(b.amount)}</span>
        </p>
        <p className="mt-2 flex min-h-8 justify-end"><span key={b.kind} className="stamp stamp-in">{k.stamp}</span></p>
      </div>
    </div>
  );
}

function Numbers({ onProof }) {
  const [p, setP] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { getProof().then(setP).catch(() => setFailed(true)); }, []);
  const s = p?.accuracy?.standard, h = p?.accuracy?.hard;
  const rows = p ? [
    s && [`${s.silent_errors} of ${s.bills}`, 'silent errors on printed bill photos', `${s.fields_right} of ${s.fields} fields read right`],
    h && [`${h.silent_errors} vs ${h.baseline_silent_errors ?? '—'}`, 'silent errors on 40 harder photos', 'with our checks, against a plain AI reader'],
    [`${p.cards.length}`, 'rule cards with dates and citations', `${p.examples} worked examples, each run as a test`],
    [`${Object.keys(NAMES).length}`, 'languages, text and voice', 'chosen by the person, never assumed'],
  ].filter(Boolean) : [];
  return (
    <section id="proof" aria-labelledby="proof-h">
      <div>
        <h2 id="proof-h" className="serif scroll-mt-16 text-3xl font-bold">What you can check yourself</h2>
        <p className="mt-2 max-w-2xl text-gray-600">A silent error is a wrong field that nothing stopped. Every bill is fictional.</p>
        {failed ? <p role="alert" className="mt-6">The figures could not be loaded. Reload the page to try again.</p> : (
          <dl className="mt-6 grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
            {(rows.length ? rows : [0, 1, 2, 3].map(() => null)).map((r, i) => (
              <div key={i} className="grid min-w-0 content-start gap-1">
                {r ? (<><dt className="order-2 font-semibold">{r[1]}</dt>
                        <dd className="serif order-1 text-4xl font-bold tabular-nums text-accent-800">{r[0]}</dd>
                        <dd className="order-3 text-sm text-gray-600">{r[2]}</dd></>)
                   : <div className="skeleton h-24 rounded" aria-hidden="true" />}
              </div>
            ))}
          </dl>
        )}
        <button type="button" onClick={onProof} className="mt-4 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-accent-700 underline">
          <FileSearch className="h-4 w-4" aria-hidden="true" />View proof
        </button>
      </div>
    </section>
  );
}

export default function Tour({ clients = [] }) {
  const { all, a, pick, choice, setChoice } = useSample(clients);
  const [others, setOthers] = useState(null);  // null: loading
  const [kind, setKind] = useState('W1');
  const [proof, setProof] = useState(false);
  useEffect(() => { getBills().then(setOthers).catch(() => setOthers([])); }, []);
  const bills = [a && { ...a, kind: 'W1', amount: a.value },
    ...(others ?? [])].filter(Boolean);
  // the picked bill; another one stands in only once the sample has failed, never while it loads (the page would show the wrong case first)
  const b = bills.find((x) => x.kind === kind) ?? (all === null ? undefined : bills[0]);
  const k = KINDS[b?.kind ?? 'W1'];

  return (
    <div className="min-h-screen overflow-x-clip">
      <header className="sticky top-0 z-20 bg-[var(--paper)]/90 backdrop-blur-sm">
        <nav className={`${wrap} flex items-center justify-between gap-3 py-2`} aria-label="Main">
          <a href="#top" className="flex min-h-11 items-center gap-2">
            <img src="/logo.png" alt="" width="36" height="36" className="h-9 w-9 rounded-full" />
            <span className="serif text-xl font-bold">Vouchsafe</span>
          </a>
          <a href={OPEN_HREF} className="btn-press inline-flex min-h-11 items-center rounded-lg border border-gray-400 px-3 text-sm font-semibold">Sign in</a>
        </nav>
      </header>
      <main className={`${wrap} grid gap-16 pb-16`}>
        <section id="top" aria-labelledby="hero-h" className="hero-in grid gap-x-12 gap-y-8 pt-6 sm:pt-10 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:items-start">
          <div className="min-w-0">
            <h1 id="hero-h" className="serif text-balance text-[2.5rem] font-bold leading-[1.05] sm:text-6xl">{k.q}</h1>
            <p className="mt-4 max-w-lg text-pretty text-lg leading-relaxed">{k.line}</p>
            <fieldset className="mt-6">
              <legend className="text-sm font-semibold text-gray-600">Pick a bill to follow</legend>
              <div className="mt-2 flex flex-wrap gap-2">
                {Object.keys(KINDS).map((id) => (  /* all three always, so the row does not grow as the bills arrive */
                  <button key={id} type="button" disabled={!bills.some((x) => x.kind === id)} aria-pressed={b?.kind === id} onClick={() => setKind(id)}
                          className={`btn-press min-h-11 rounded-full border px-4 text-sm font-semibold ${b?.kind === id ? 'border-accent-800 bg-accent-800 text-white' : 'border-gray-400 bg-white'}`}>
                    {KINDS[id].label}
                  </button>
                ))}
              </div>
            </fieldset>
            <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2">
              <a href={OPEN_HREF} className={`${primary} btn-press`}>Open the demo</a>
              <a href="#quick" className="inline-flex min-h-11 items-center font-semibold text-accent-700 underline">See it in 3 minutes</a>
              <a href="#quick?step=safeguards" className="inline-flex min-h-11 items-center font-semibold text-accent-700 underline">Test AI safeguards</a>
              <a href="#quick?guide=presenter" className="inline-flex min-h-11 items-center font-semibold text-accent-700 underline">Demo guide</a>
            </div>
            <p className="mt-3 text-sm text-gray-600">All data is fictional and the GST portal is simulated.</p>
          </div>
          <div className="min-w-0">
            {b ? <Desk b={b} a={a} bill={<Bill b={b} />} all={all} pick={pick} choice={choice} setChoice={setChoice} />
              : all === null || others === null ? <div className="skeleton h-96 rounded-3xl" aria-hidden="true" />
              : <p role="alert">The sample bills could not be loaded. Reload to try again.</p>}
          </div>
        </section>
        {/* held back until the data is in: before it they would show, then be pushed away */}
        {all !== null && others !== null && (
          <>
            <Numbers onProof={() => setProof(true)} />
            <Tagline />
            <Faq />
          </>
        )}
      </main>
      <footer className={`${wrap} flex flex-wrap items-center justify-between gap-3 pb-8 text-sm text-gray-600`}>
        <span>Vouchsafe prepares. A person approves and files. It never moves money.</span>
        <a href={OPEN_HREF} className="inline-flex min-h-11 items-center font-semibold text-accent-700 underline">Sign in</a>
      </footer>
      {proof && <Proof onClose={() => setProof(false)} />}
    </div>
  );
}
