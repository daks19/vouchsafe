import React, { useEffect, useRef, useState } from 'react';
import { Briefcase, Cog, FileSearch, Smartphone, Stamp, Truck } from 'lucide-react';
import { getBills, getProof } from '../../api';
import { rupees } from '../case/caseWords';
import { CaseFace, NAMES, OPEN_HREF, Phone, day, primary, useSample, wrap } from './Landing';
import Proof from './Proof';
import { ApproveStep, CheckStep, DecideStep, DraftStep, Evidence, GuardStep, PrepareStep, ReadStep, SupplierDays } from './Steps';

// The landing at /: one bill goes down the page, and a rail shows whose
// turn it is. It stops at "You": Vouchsafe prepares, a person files.

// The three kinds of case, each its own bill and its own story. Who is asked differs; the CA and "You" never do.
const KINDS = {
  W1: { label: 'On the portal, no bill', q: 'Did this order arrive?', stamp: 'No bill at the shop', amount: 'Invoice amount',
        line: 'The GST portal shows a purchase with no bill. We ask the shop; the CA decides.', asked: ['Shop', Smartphone] },
  W2: { label: 'Not on GSTR-2B', q: 'Did the supplier report this bill?', stamp: 'Not on GSTR-2B', amount: 'GST held back',
        line: 'The shop has the bill, but GSTR-2B does not show it, so its GST waits. We ask the supplier; the CA decides.', asked: ['Supplier', Truck] },
  W3: { label: 'Registration cancelled', q: 'Is this supplier still registered?', stamp: 'Registration cancelled', amount: 'GST at risk',
        line: "The supplier's registration was cancelled from a past date. We keep the evidence; the CA decides.", asked: null },
};

const SOFTWARE = ['Software', Cog], CA = ['CA', Briefcase], YOU = ['You', Stamp];
// whose turn each step is: 'asked' is the shop or the supplier, by the bill (no one, for a cancelled registration)
const STEPS = [
  { id: 'top', title: 'The bill', who: SOFTWARE },
  { id: 'read', title: 'Read', who: SOFTWARE, text: {
    W1: "Vouchsafe reads the portal's record of this invoice and finds no bill for it in the shop's books.",
    W2: "Vouchsafe reads the shop's photo of the bill. A field it cannot read stays empty and asks for a new photo: it never guesses.",
    W3: "Vouchsafe reads the shop's bills from this supplier. A field it cannot read stays empty and asks for a new photo." } },
  { id: 'check', title: 'Check', who: SOFTWARE, text: {
    W1: 'On GSTR-2B, in no book. A tested rule card, with its law citation, opens a case and its deadline.',
    W2: 'In the books, not on GSTR-2B, so its GST cannot be claimed yet. A tested rule card opens a case.',
    W3: (b) => `The portal shows the registration cancelled from ${day(b.effective_from)}. Bills after that date carry GST at risk.` } },
  { id: 'draft', title: 'Draft', who: SOFTWARE, text: {
    W1: 'A question to the shop, in the language that person chose, with the invoice’s own figures.',
    W2: 'A message to the supplier asking them to report the bill, with its figures.',
    W3: 'A note for the CA with the evidence. There is no one to ask.' } },
  { id: 'guard', title: 'Guard', who: SOFTWARE, text: 'Every figure in the words is checked against the case. A number the case did not compute blocks it.' },
  { id: 'approve', title: 'Approve', who: YOU, text: 'A person approves the exact words. Only then does anything go out.' },
  { id: 'answer', title: 'Answer', who: 'asked', text: {
    W1: 'The shop answers by voice or text: arrived, still coming, or never ordered.',
    W2: 'The supplier replies, and Vouchsafe checks the portal every day until the bill shows.',
    W3: "No one to ask: the portal's record is the evidence." } },
  { id: 'decide', title: 'Decide', who: CA, text: {
    W1: "The CA reads the shop's own words beside the evidence and picks the IMS action. Nothing is rejected on its own.",
    W2: 'Once the bill shows on GSTR-2B its GST can be claimed. If it never does, the CA decides.',
    W3: 'The CA decides what to claim, with the evidence pack in hand.' } },
  { id: 'prepare', title: 'Prepare', who: SOFTWARE, text: 'The GSTR-3B figures come from code, not from the AI, in a pack the CA can print.' },
  { id: 'file', title: 'File', who: YOU, text: 'Vouchsafe prepares. A person files. No money moves.' },
];
const holder = (s, kind) => (s.who === 'asked' ? KINDS[kind].asked ?? SOFTWARE : s.who);
const say = (s, b) => { const t = typeof s.text === 'object' ? s.text[b.kind] : s.text; return typeof t === 'function' ? t(b) : t; };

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

// Whose turn: the step list on a wide screen, the four holders on a phone. Links, so Tab, Enter and Back all work.
function Rail({ on, kind }) {
  const list = useRef(null);
  const arrows = (e) => {
    const links = [...list.current.querySelectorAll('a')], i = links.indexOf(document.activeElement);
    const to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: links.length - 1 }[e.key];
    if (to === undefined || i < 0) return;
    e.preventDefault();
    links[Math.max(0, Math.min(links.length - 1, to))].focus();
  };
  return (
    <nav aria-label="Whose turn it is" className="sticky top-20 hidden self-start lg:block">
      <ol ref={list} onKeyDown={arrows} className="relative ml-3 border-l-2 border-gray-300">
        {/* the line fills to the step in view, and stops at the last: a person files */}
        <span aria-hidden="true" className="absolute -left-0.5 top-0 w-0.5 origin-top bg-accent-600 motion-safe:transition-transform motion-safe:duration-700"
              style={{ height: '100%', transform: `scaleY(${(on + 0.5) / STEPS.length})` }} />
        {STEPS.map((s, i) => {
          const [who, Icon] = holder(s, kind);
          return (
            <li key={s.id}>
              <a href={`#${s.id}`} aria-current={on === i ? 'step' : undefined}
                 className={`-ml-px flex min-h-11 items-center gap-2 border-l-2 py-1 pl-4 pr-2 ${on === i ? 'border-accent-600 font-semibold text-gray-900' : 'border-transparent text-gray-600 hover:text-gray-900'}`}>
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{i ? `${i}. ` : ''}{s.title}</span>
                <span className="ml-auto text-xs">{who}</span>
              </a>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

function PhoneRail({ on, kind }) {
  const s = STEPS[on], [who] = holder(s, kind);
  const holders = [SOFTWARE, KINDS[kind].asked ?? ['No one to ask', null], CA, YOU];
  return (
    <div className="sticky top-[61px] z-10 border-b border-gray-300 bg-[var(--paper)] lg:hidden">
      <div className={`${wrap} flex items-center gap-3 py-2 text-sm`}>
        <ol className="flex flex-1 items-center gap-1" aria-label="Whose turn it is">
          {holders.map(([label, Icon]) => (
            <li key={label} aria-current={label === who ? 'step' : undefined}
                className={`flex min-h-9 items-center gap-1 rounded-full px-2 ${label === who ? 'bg-accent-600 font-semibold text-white' : Icon ? 'text-gray-600' : 'text-gray-500 line-through'}`}>
              {Icon && <Icon className="h-4 w-4" aria-hidden="true" />}<span className={label === who ? '' : 'sr-only sm:not-sr-only'}>{label}</span>
            </li>
          ))}
        </ol>
        <label className="shrink-0">
          <span className="sr-only">Go to step</span>
          <select value={s.id} onChange={(e) => { window.location.hash = e.target.value; }} className="min-h-9 rounded-full border border-gray-400 bg-white px-3 font-semibold">
            {STEPS.map((x, i) => <option key={x.id} value={x.id}>{i ? `${i}. ` : ''}{x.title}</option>)}
          </select>
        </label>
      </div>
    </div>
  );
}

// One step: whose turn, what happens to this bill, and (as each is built) the thing the visitor does.
function Chapter({ s, i, b, children }) {
  const [who, Icon] = holder(s, b.kind);
  return (
    <section id={s.id} aria-labelledby={`${s.id}-h`} className="min-h-[26rem] scroll-mt-32 border-t border-gray-300 py-14 lg:scroll-mt-20">
      <p className="flex items-center gap-2 text-sm font-semibold text-accent-700">
        <Icon className="h-4 w-4" aria-hidden="true" />{s.who === 'asked' && !KINDS[b.kind].asked ? 'No one to ask' : who === 'You' ? 'Your turn' : `${who}'s turn`} · step {i} of {STEPS.length - 1}
      </p>
      <h2 id={`${s.id}-h`} className="serif mt-2 text-4xl font-bold sm:text-5xl">{s.title}</h2>
      <p className="mt-3 max-w-xl text-lg leading-relaxed">{say(s, b)}</p>
      <div className="mt-8">{children ?? <p className="max-w-md rounded-xl border border-dashed border-gray-400 p-5 text-sm text-gray-600">This step’s hands-on part is being built.</p>}</div>
    </section>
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
  const [on, setOn] = useState(0);
  const [proof, setProof] = useState(false);
  useEffect(() => { getBills().then(setOthers).catch(() => setOthers([])); }, []);
  const bills = [a && { ...a, kind: 'W1', amount: a.value },
    ...(others ?? [])].filter(Boolean);
  // the picked bill; another one stands in only once the sample has failed, never while it loads (the page would show the wrong case first)
  const b = bills.find((x) => x.kind === kind) ?? (all === null ? undefined : bills[0]);
  const k = KINDS[b?.kind ?? 'W1'];

  // the step in view is the one crossing the middle of the screen
  useEffect(() => {
    const seen = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && setOn(STEPS.findIndex((s) => s.id === e.target.id))),
      { rootMargin: '-45% 0px -50% 0px' });
    STEPS.forEach((s) => { const el = document.getElementById(s.id); if (el) seen.observe(el); });
    // a link straight to a step: the steps were drawn after the browser looked for it, so go there now
    if (b) document.getElementById(location.hash.slice(1))?.scrollIntoView();
    return () => seen.disconnect();
  }, [!!b]);  // eslint-disable-line react-hooks/exhaustive-deps

  // this bill's client in the visitor's own copy of the practice (ids differ per copy): its case and its return pack
  const mine = b && clients.find((c) => c.name === b.client);
  const slot = b && {
    read: <ReadStep b={b} />,
    check: <CheckStep b={b} />,
    draft: <DraftStep key={b.case_id + b.lang} b={b} langs={b.kind === 'W1' && all?.length > 1 ? all.map((x) => x.lang) : null} pick={pick} />,
    guard: <GuardStep key={b.case_id + b.lang} b={b} />,
    approve: <ApproveStep key={b.case_id + b.lang} b={b} />,
    answer: { W1: <div className="max-w-sm"><Phone a={a} choice={choice} setChoice={setChoice} /></div>, W2: <SupplierDays b={b} />, W3: <Evidence b={b} /> }[b.kind],
    decide: <DecideStep key={b.case_id} b={b} face={b.kind === 'W1' && <div className="max-w-md"><CaseFace a={a} choice={choice} /></div>}
                        decision={b.kind === 'W1' && choice !== 'never_ordered' ? null : b.later.decision} />,
    prepare: <PrepareStep b={b} pack={mine && `#return-pack?client=${mine.id}`} />,
    file: (
      <div className="flex flex-wrap gap-3">
        {mine && <a href={`#case/${mine.id}/${encodeURIComponent(b.case_id)}`} className={primary}>Follow this case in the CA's day</a>}
        <a href={OPEN_HREF} className="inline-flex min-h-12 items-center rounded-lg border border-gray-400 px-5 font-semibold hover:bg-white">Open the CA's day</a>
      </div>
    ),
  };
  return (
    <div className="min-h-screen overflow-x-clip">{/* a stamp lands at 1.8x size: never let it widen the page */}
      <header className="sticky top-0 z-20 border-b border-gray-300 bg-[var(--paper)]">
        <nav className={`${wrap} flex items-center justify-between gap-3 py-2`} aria-label="Main">
          <a href="#top" className="flex min-h-11 items-center gap-2">
            <span aria-hidden="true" className="serif grid h-8 w-8 place-items-center rounded-lg bg-accent-800 text-lg font-bold text-white">V</span>
            <span className="serif text-xl font-bold">Vouchsafe</span>
          </a>
          <a href={OPEN_HREF} className="inline-flex min-h-11 items-center rounded-lg border border-gray-400 px-3 text-sm font-semibold hover:bg-white">Open the CA's day</a>
        </nav>
      </header>
      <PhoneRail on={on} kind={b?.kind ?? kind} />

      <div className={`${wrap} lg:grid lg:grid-cols-[13rem_minmax(0,1fr)] lg:gap-x-12`}>
        {b ? <Rail on={on} kind={b.kind} /> : <div className="hidden lg:block" />}
        <main>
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
              <p className="mt-5"><a href="#read" className={primary}>Follow it, step by step</a></p>
              <p className="mt-4 text-sm text-gray-600">No sign-in. All data is fictional and the GST portal is simulated.</p>
            </div>
            <figure aria-label={b ? `Bill from ${b.supplier}` : undefined} className="mx-auto grid min-h-[340px] w-full min-w-0 max-w-md content-center rounded-3xl bg-[var(--counter)] px-4 py-7 sm:px-8">
              {b ? <div key={b.kind + (b.invoice_no ?? '')} className="slip-swap -rotate-2"><Bill b={b} /></div>
                : all === null || others === null ? <div className="skeleton h-64 rounded-2xl" aria-hidden="true" />
                : <p>The sample bills could not be loaded. Reload to try again.</p>}
            </figure>
          </section>

          {b && STEPS.slice(1).map((s, i) => (
            <Chapter key={s.id} s={s} i={i + 1} b={b}>
              {slot?.[s.id]}
            </Chapter>
          ))}
        </main>
      </div>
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
