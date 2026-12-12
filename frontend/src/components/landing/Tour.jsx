import React, { useEffect, useRef, useState } from 'react';
import { FileSearch } from 'lucide-react';
import { getBills, getProof } from '../../api';
import { rupees } from '../case/caseWords';
import { NAMES, OPEN_HREF, day, primary, useSample, wrap } from './Landing';
import Proof from './Proof';
import FilmStage from './FilmStage';
import TryIt from './TryIt';
const WANTS_MOTION = '(min-width: 1024px) and (prefers-reduced-motion: no-preference)';  // same as motion.js, which is not loaded until wanted

// The landing at /: pick a bill, watch it go through the five phases (the film, played by the scroll), then try each
// part by hand. It stops at "You": Vouchsafe prepares, a person files.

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
    <section id="proof" aria-labelledby="proof-h" className="border-t border-gray-300 bg-white">
      <div className={`${wrap} py-16 sm:py-20`}>
        <h2 id="proof-h" className="serif scroll-mt-16 text-4xl font-bold">What you can check yourself</h2>
        <p className="mt-2 max-w-2xl text-gray-600">A silent error is a wrong field that nothing stopped. Every bill is fictional.</p>
        {failed ? <p role="alert" className="mt-6">The figures could not be loaded. Reload the page to try again.</p> : (
          <dl className="mt-8 border-b border-gray-300">
            {(rows.length ? rows : [0, 1, 2, 3].map(() => null)).map((r, i) => (
              <div key={i} className="grid items-baseline gap-x-6 border-t border-gray-300 py-4 sm:grid-cols-[10rem_1fr_1fr]">
                {r ? (<><dt className="order-2 font-semibold">{r[1]}</dt>
                        <dd className="serif order-1 text-3xl font-bold tabular-nums text-accent-800">{r[0]}</dd>
                        <dd className="order-3 text-sm text-gray-600">{r[2]}</dd></>)
                   : <div className="skeleton h-10 rounded sm:col-span-3" aria-hidden="true" />}
              </div>
            ))}
          </dl>
        )}
        <button type="button" onClick={onProof} className="mt-4 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-accent-700 underline">
          <FileSearch className="h-4 w-4" aria-hidden="true" />What is real and what is simulated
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

  // scroll motion: after first paint, once the steps exist, and only where it is wanted (wide screen, motion allowed)
  const page = useRef(null);
  useEffect(() => {
    if (!b || !matchMedia(WANTS_MOTION).matches) return undefined;
    let stop, gone = false;
    const go = () => import('./motion').then((m) => { if (!gone) stop = m.default(page.current); });
    const wait = window.requestIdleCallback ? requestIdleCallback(go) : setTimeout(go, 200);
    return () => { gone = true; (window.cancelIdleCallback ?? clearTimeout)(wait); stop?.(); };
  }, [!!b]);  // eslint-disable-line react-hooks/exhaustive-deps

  // a link straight to a phase or to Try it yourself: those were drawn after the browser looked for it, so go there now
  useEffect(() => { if (b) document.getElementById(location.hash.slice(1))?.scrollIntoView(); }, [!!b, others !== null]);  // eslint-disable-line react-hooks/exhaustive-deps

  // this bill's client in the visitor's own copy of the practice (ids differ per copy): its case and its return pack
  const mine = b && clients.find((c) => c.name === b.client);
  return (
    <div ref={page} className="min-h-screen overflow-x-clip">{/* a stamp lands at 1.8x size: never let it widen the page */}
      <header className="sticky top-0 z-20 border-b border-gray-300 bg-[var(--paper)]">
        <nav className={`${wrap} flex items-center justify-between gap-3 py-2`} aria-label="Main">
          <a href="#top" className="flex min-h-11 items-center gap-2">
            <img src="/logo.png" alt="" width="36" height="36" className="h-9 w-9 rounded-full" />
            <span className="serif text-xl font-bold">Vouchsafe</span>
          </a>
          <a href={OPEN_HREF} className="inline-flex min-h-11 items-center rounded-lg border border-gray-400 px-3 text-sm font-semibold hover:bg-white">Open the prototype</a>
        </nav>
      </header>
      <main>
        <div className={wrap}>
          <section id="top" aria-labelledby="hero-h" className="grid gap-x-12 gap-y-6 py-8 sm:py-12 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] xl:items-center">
            <div className="min-w-0">
              <h1 id="hero-h" className="serif text-[2.75rem] font-bold leading-[1] sm:text-6xl lg:text-[4.5rem]">{k.q}</h1>
              <p className="mt-4 max-w-lg text-lg leading-relaxed">{k.line}</p>
              <fieldset className="mt-6">
                <legend className="text-sm font-semibold text-gray-600">Pick a bill to follow</legend>
                <div className="mt-2 flex flex-wrap gap-2">
                  {Object.keys(KINDS).map((id) => (  /* all three always, so the row does not grow as the bills arrive */
                    <button key={id} type="button" disabled={!bills.some((x) => x.kind === id)} aria-pressed={b?.kind === id} onClick={() => setKind(id)}
                            className={`min-h-11 rounded-full border px-4 text-sm font-semibold ${b?.kind === id ? 'border-accent-800 bg-accent-800 text-white' : 'border-gray-400 bg-white hover:bg-gray-50'}`}>
                      {KINDS[id].label}
                    </button>
                  ))}
                </div>
              </fieldset>
              <p className="mt-5"><a href="#find" className={primary}>Watch it, step by step</a></p>
              <p className="mt-4 text-sm text-gray-600">No sign-in. All data is fictional and the GST portal is simulated.</p>
            </div>
            <figure aria-label={b ? `Bill from ${b.supplier}` : undefined} className="mx-auto grid min-h-[340px] w-full min-w-0 max-w-md content-center rounded-3xl bg-[var(--counter)] px-4 py-7 sm:px-8">
              {b ? <div key={b.kind + (b.invoice_no ?? '')} className="slip-swap -rotate-2"><Bill b={b} /></div>
                : all === null || others === null ? <div className="skeleton h-64 rounded-2xl" aria-hidden="true" />
                : <p>The sample bills could not be loaded. Reload to try again.</p>}
            </figure>
          </section>
        </div>
        {b && <FilmStage b={b} a={a} bill={<Bill b={b} />} />}
        {b && <TryIt b={b} a={a} all={all} pick={pick} choice={choice} setChoice={setChoice} mine={mine} />}
      </main>
      {/* below the steps, so held back until they are drawn: before the data they would show, then be pushed away */}
      {all !== null && others !== null && (
        <>
          <Numbers onProof={() => setProof(true)} />
          <footer className={`${wrap} py-6 text-sm text-gray-600`}>Vouchsafe prepares. A person approves and files. It never moves money.</footer>
        </>
      )}
      {proof && <Proof onClose={() => setProof(false)} />}
    </div>
  );
}
