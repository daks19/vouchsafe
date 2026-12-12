import React, { useEffect, useRef, useState } from 'react';
import { FileSearch } from 'lucide-react';
import { getProof, getSamples } from '../../api';
import Proof from './Proof';
import { rupees } from '../case/caseWords';

// The main buttons open the CA's day across the whole sample practice, not one case.
export const OPEN_HREF = '#today';

// Every language a message can go out in (gstagent/language.py), by its own name.
export const NAMES = { 'en-IN': 'English', 'hi-IN': 'हिन्दी', 'bn-IN': 'বাংলা', 'te-IN': 'తెలుగు', 'mr-IN': 'मराठी', 'ta-IN': 'தமிழ்',
  'gu-IN': 'ગુજરાતી', 'kn-IN': 'ಕನ್ನಡ', 'ml-IN': 'മലയാളം', 'od-IN': 'ଓଡ଼ିଆ', 'pa-IN': 'ਪੰਜਾਬੀ' };
const LANGUAGES = Object.values(NAMES);
export const tag = (code) => code.slice(0, 2).replace('od', 'or');  // the HTML language tag: Odia is "or"

export const day = (iso) => new Date(`${iso}T00:00:00+05:30`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });

// the hero's card has this height before the sample arrives and after, so the page does not jump when it does
const CARD = 'min-h-[340px]';
export const primary = 'inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-accent-800 px-5 font-semibold text-white hover:bg-accent-900';
const secondary = 'min-h-12 items-center justify-center rounded-lg border border-gray-400 px-5 font-semibold text-gray-900 hover:bg-white';
export const wrap = 'mx-auto max-w-6xl px-4 sm:px-6';

// What each answer leads to, as the agent really routes it (agent/graph.py). Every message and IMS action still
// waits for a person.
const ANSWERS = {
  arrived: { label: 'Arrived', read: 'goods arrived', next: 'Drafts a request for the bill photo', waits: "a person's approval", stamp: 'Arrived' },
  still_coming: { label: 'Still coming', read: 'still coming', next: 'Proposes “Pending” in IMS', waits: "the CA's approval", stamp: 'On its way' },
  never_ordered: { label: 'Never ordered', read: 'never ordered', next: 'Hands the case to the CA. Nothing is rejected on its own', waits: "the CA's decision", stamp: 'CA to decide' },
};

// The sample questions, the one shown, and the address of its case in this visitor's own copy of the practice
// (`clients` is that copy's list: empty until the practice is made).
export function useSample(clients) {
  const [all, setAll] = useState(null);  // null: loading
  const [lang, setLang] = useState(() => sessionStorage.getItem('vs_landing_lang') || 'en-IN');  // English first: no regional language is the default
  const [choice, setChoice] = useState('never_ordered');
  useEffect(() => {
    // once more after a pause: right after a deploy the server may still be starting
    getSamples().catch(() => new Promise((r) => setTimeout(r, 3000)).then(getSamples)).then(setAll).catch(() => setAll([]));
  }, []);
  const a = all?.find((x) => x.lang === lang) || all?.[0];
  // client ids differ per copy, so the link is built here; a real link opens in a new tab like any other
  const client = a && clients.find((x) => x.name === a.client);
  return {
    all, a, lang, choice, setChoice, href: client ? `#case/${client.id}/${encodeURIComponent(a.case_id)}` : null,
    pick: (code) => { sessionStorage.setItem('vs_landing_lang', code); setLang(code); },
  };
}

// The invoice itself, the one object the page follows. Its number is always top left.
function Slip({ a, stamp }) {
  return (
    <div className="slip-wrap">
      <div className="slip">
        <p className="flex flex-wrap items-baseline justify-between gap-x-3 pb-2">
          <span className="font-mono text-base font-bold text-accent-700">{a.invoice_no}</span>
          <span className="text-xs text-gray-600">GST portal (simulated)</span>
        </p>
        <p className="serif rule-dashed pt-2 text-2xl font-bold leading-tight">{a.supplier}</p>
        <p className="mt-1 text-sm text-gray-600">{day(a.invoice_date)}, billed to {a.client} (fictional)</p>
        <p className="rule-dashed mt-3 flex items-baseline justify-between gap-4 pt-3">
          <span className="text-sm">Invoice amount</span>
          <span className="serif text-3xl font-bold tabular-nums">{rupees(a.value)}</span>
        </p>
        <p className="mt-2 flex min-h-8 justify-end"><span key={stamp} className="stamp stamp-in">{stamp}</span></p>
      </div>
    </div>
  );
}

// The shop's phone: the question in that person's language, and the three answers the visitor can try.
export function Phone({ a, choice, setChoice }) {
  const name = a.to.split(' (')[0];
  return (
    <div className="handset">
      <div className="screen">
        <p className="mb-2 text-xs font-semibold text-gray-600">{name}'s phone (receives goods at the shop)</p>
        <p lang={tag(a.lang)} className="mr-4 rounded-2xl rounded-tl-sm bg-white px-3 py-2 text-sm leading-[1.7] [overflow-wrap:anywhere]">{a.text}</p>
        {setChoice && (
          <>
            <p lang={tag(a.lang)} className="ml-8 mt-2 rounded-2xl rounded-tr-sm bg-accent-100 px-3 py-2 text-sm font-semibold leading-[1.7] [overflow-wrap:anywhere]" aria-live="polite">{a.replies[choice]}</p>
            <p className="mt-3 text-xs font-semibold text-gray-600">Answer as {name}:</p>
            <div className="mt-1 grid grid-cols-3 gap-1.5" role="group" aria-label={`Answer as ${name}`}>
              {Object.entries(ANSWERS).map(([key, v]) => (
                <button key={key} type="button" aria-pressed={choice === key} onClick={() => setChoice(key)}
                        className={`min-h-11 rounded-xl border px-1 text-[0.8rem] font-semibold leading-tight ${choice === key ? 'border-accent-800 bg-accent-800 text-white' : 'border-gray-400 bg-white'}`}>{v.label}</button>
              ))}
            </div>
            <p className="mt-2 text-xs text-gray-600">Example replies: nothing here is saved to the case.</p>
          </>
        )}
      </div>
    </div>
  );
}

// What the CA sees: the shop's words, the reading of them, and what is waiting, each kept apart.
export function CaseFace({ a, choice }) {
  const name = a.to.split(' (')[0];
  const v = ANSWERS[choice];
  return (
    <div className="text-gray-900">
      <span className="folder-tab">The CA's file · {a.invoice_no}</span>
      <div className="folder">
        <div className="rounded-md bg-white px-4 py-3">
          <p className="text-sm text-gray-600">{name} said</p>
          <p lang={tag(a.lang)} className="mt-1 text-xl font-bold leading-relaxed [overflow-wrap:anywhere]">{a.replies[choice]}</p>
          <dl className="mt-3 divide-y divide-gray-200 border-t border-gray-200 text-sm">
            {[['Vouchsafe read it as', v.read], ['What it does next', v.next], ['Waiting for', v.waits]].map(([k, val]) => (
              <div key={k} className="flex justify-between gap-4 py-2"><dt className="shrink-0 text-gray-600">{k}</dt><dd className="text-right font-semibold">{val}</dd></div>
            ))}
          </dl>
        </div>
      </div>
    </div>
  );
}

// The hero: the slip on the counter. The question to the shop is told once, in the story below.
function Counter({ a }) {
  return (
    <figure key={a.lang} aria-label={`Invoice ${a.invoice_no}`} className={`slip-swap relative mx-auto grid w-full min-w-0 max-w-md content-center rounded-3xl bg-[var(--counter)] px-4 py-7 sm:px-8 ${CARD}`}>
      <div className="-rotate-2"><Slip a={a} stamp="No bill at the shop" /></div>
    </figure>
  );
}

// Every language by its own name, in one picker. Until the list arrives the picker is a disabled English, same size.
export function Languages({ all, lang, pick }) {
  return (
    <div className="border-y border-gray-300">
      <label className={`${wrap} flex flex-wrap items-center gap-3 py-3`}>
        <span className="text-sm text-gray-600">The shop reads it in</span>
        <select value={lang} disabled={!all} onChange={(e) => pick(e.target.value)} className="min-h-11 rounded-full border border-gray-900 bg-white px-4 text-sm font-semibold">
          {all ? all.map((x) => <option key={x.lang} value={x.lang} lang={tag(x.lang)}>{NAMES[x.lang] ?? x.lang}</option>) : <option value={lang}>{NAMES[lang]}</option>}
        </select>
        <span className="text-sm text-gray-600">{LANGUAGES.length} languages</span>
      </label>
    </div>
  );
}

// The invoice in three places. On a wide screen the section pins and the slip follows the scroll itself, with a pause at
// each step; on a phone, or when less motion is asked for, each step simply shows its own still.
const STAGES = [
  ['On the counter', (a) => `Vouchsafe finds ${a.invoice_no} on GSTR-2B, finds no bill for it in the books, and opens a case with its deadline.`],
  ['On the phone', () => 'A person approves the exact message first. The shop answers by voice or text, in the language that person chose. Try an answer.'],
  ["In the CA's case", () => "The CA reads the shop's own words beside the evidence and decides. Vouchsafe prepares; a person files, and no money moves."],
];

// how far one move has gone (0 to 1) when the scroll is at p, moving between a and b, eased at both ends
const move = (p, a, b) => { const t = Math.min(1, Math.max(0, (p - a) / (b - a))); return t * t * (3 - 2 * t); };

function Journey({ a, choice, setChoice }) {
  const [on, setOn] = useState(0);
  const track = useRef(null);
  useEffect(() => {
    const el = track.current;
    let frame = 0;
    const update = () => {
      frame = 0;
      const r = el.getBoundingClientRect(), run = r.height - innerHeight;
      if (run <= 0) return; // hidden: phone or less motion
      const p = Math.min(1, Math.max(0, -r.top / run));
      const t1 = move(p, 0.2, 0.42), t2 = move(p, 0.58, 0.8);
      el.style.setProperty('--t1', t1);
      el.style.setProperty('--t2', t2);
      setOn(t2 > 0.5 ? 2 : t1 > 0.5 ? 1 : 0);
    };
    const onScroll = () => { frame ||= requestAnimationFrame(update); };
    update();
    addEventListener('scroll', onScroll, { passive: true });
    addEventListener('resize', onScroll);
    return () => { removeEventListener('scroll', onScroll); removeEventListener('resize', onScroll); cancelAnimationFrame(frame); };
  }, []);
  // Tab onto the phone's answers scrolls to the pause where the phone is up
  const toPhone = (e) => {
    if (on === 1 || !e.target.matches(':focus-visible')) return;
    const r = track.current.getBoundingClientRect();
    scrollTo({ top: scrollY + r.top + 0.5 * (r.height - innerHeight) });
  };
  const stamp = ['No bill at the shop', 'Shop asked', ANSWERS[choice].stamp];
  const still = [
    <Slip a={a} stamp={stamp[0]} />,
    <Phone a={a} choice={choice} setChoice={setChoice} />,
    <CaseFace a={a} choice={choice} />,
  ];
  return (
    <div className="mt-8">
      {/* with less motion there is no stage, so a wide screen shows the three stills side by side */}
      <ol className="lg:motion-safe:hidden lg:motion-reduce:grid lg:motion-reduce:grid-cols-3 lg:motion-reduce:items-start lg:motion-reduce:gap-8">
        {STAGES.map(([title, text], i) => (
          <li key={title} className="border-t border-white/25 py-6">
            <p className="font-mono text-sm text-accent-200">{i + 1} of 3</p>
            <h3 className="serif mt-1 text-3xl font-bold">{title}</h3>
            <p className="mt-3 max-w-md text-lg leading-relaxed text-accent-100">{text(a)}</p>
            <div className="mt-5 max-w-sm">{still[i]}</div>
          </li>
        ))}
      </ol>
      <div ref={track} className="story hidden h-[300vh] lg:motion-safe:block">
        <div className="sticky top-16 grid h-[calc(100vh-4rem)] grid-cols-2 items-center gap-x-16">
          <div className="relative h-56">
            {STAGES.map(([title, text], i) => (
              <div key={title} className="story-text border-t border-white/25 pt-6" data-i={i} aria-hidden={on !== i}>
                <p className="font-mono text-sm text-accent-200">{i + 1} of 3</p>
                <h3 className="serif mt-1 text-3xl font-bold">{title}</h3>
                <p className="mt-3 max-w-md text-lg leading-relaxed text-accent-100">{text(a)}</p>
              </div>
            ))}
          </div>
          <div className="stage">
            <div className="stage-slip"><Slip a={a} stamp={stamp[on]} /></div>
            <div className="stage-panel stage-answers" data-on={on === 1} onFocus={toPhone}>
              <Phone a={a} choice={choice} setChoice={setChoice} />
            </div>
            <div className="stage-panel stage-case" data-on={on === 2} aria-hidden={on !== 2}><CaseFace a={a} choice={choice} /></div>
          </div>
        </div>
      </div>
    </div>
  );
}

// The proof that it asks first: the words around the amount, and what happens if the amount is changed.
function Asks({ a }) {
  const [changed, setChanged] = useState(false);
  const real = rupees(a.value), fake = rupees(Number(a.value) + 5000);
  const [head, tail = ''] = a.text.split(real);
  const before = head.trim().split(/\s+/).slice(-4).join(' '), after = tail.trim().split(/\s+/).slice(0, 4).join(' ');  // whole words, in any script
  const line = (label, amount) => (
    <p className="py-1.5">
      <span className="block text-xs font-semibold text-gray-600">{label}</span>
      <span lang={tag(a.lang)} className="text-base leading-[1.8] [overflow-wrap:anywhere]">…{before} {amount} {after}…</span>
    </p>
  );
  return (
    <section aria-labelledby="asks-h" className={`${wrap} grid gap-x-16 gap-y-8 py-16 sm:py-24 lg:grid-cols-2 lg:items-center`}>
      <div>
        <h2 id="asks-h" className="serif text-4xl font-bold">It asks before it sends</h2>
        <p className="mt-3 max-w-md text-lg leading-relaxed">A person approves the exact words. Every figure in them comes from the books and the portal, never from the AI.</p>
        <button type="button" aria-pressed={changed} onClick={() => setChanged(!changed)} className={`mt-5 inline-flex ${secondary}`}>
          {changed ? 'Put the amount back' : 'What if the AI changed the amount?'}
        </button>
        <p className="mt-3 max-w-md text-sm text-gray-600">An example of the number check that runs on every message in the app.</p>
      </div>
      <div className="slip-wrap max-w-md justify-self-center lg:justify-self-end">
        <div className="slip">
          {line('Approved words', <strong>{real}</strong>)}
          {changed && line('Changed by the AI', <mark className="rounded bg-red-100 px-1 font-bold text-[var(--stamp)]">{fake}</mark>)}
          <p role="status" className="rule-dashed mt-2 flex min-h-12 items-center justify-between gap-4 pt-3 text-sm">
            <span>{changed ? `Not sent: ${fake} is not a figure of this case.` : 'Waiting for approval. Nothing is sent yet.'}</span>
            <span key={String(changed)} className="stamp stamp-in">{changed ? 'Blocked' : 'Your OK?'}</span>
          </p>
        </div>
      </div>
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
    [`${LANGUAGES.length}`, 'languages, text and voice', 'chosen by the person, never assumed'],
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

// The first screen of the public demo: one invoice, from the question to the person who decides it.
export default function Landing({ clients = [] }) {
  const [proof, setProof] = useState(false);
  const { all, a, lang, href, pick, choice, setChoice } = useSample(clients);
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-gray-300 bg-[var(--paper)]">
        <nav className={`${wrap} flex items-center justify-between gap-3 py-2`} aria-label="Main">
          <a href="#top" className="flex min-h-11 items-center gap-2">
            <span aria-hidden="true" className="serif grid h-8 w-8 place-items-center rounded-lg bg-accent-800 text-lg font-bold text-white">V</span>
            <span className="serif text-xl font-bold">Vouchsafe</span>
          </a>
          <div className="ml-auto hidden items-center gap-6 text-sm font-medium sm:flex">
            <a href="#how" className="inline-flex min-h-11 items-center hover:underline">One invoice</a>
            <a href="#proof" className="inline-flex min-h-11 items-center hover:underline">Proof</a>
          </div>
          <a href={OPEN_HREF} className="inline-flex min-h-11 items-center rounded-lg border border-gray-400 px-3 text-sm font-semibold hover:bg-white sm:ml-3">Open the CA's day</a>
        </nav>
      </header>

      <main id="top">
        <section aria-labelledby="hero-h">
          {/* The phone reading order keeps the invoice action with its question. */}
          <div className={`${wrap} grid content-center gap-x-16 gap-y-5 py-6 sm:py-10 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] lg:py-14`}>
            <div className="min-w-0 lg:col-start-1 lg:row-start-1 lg:self-end">
              <h1 id="hero-h" className="serif text-[3.25rem] font-bold leading-[0.98] sm:text-7xl lg:text-[5.75rem]">Did this order arrive?</h1>
              <p className="mt-4 max-w-lg text-lg leading-relaxed sm:mt-6 sm:text-xl">The GST portal shows a purchase with no bill. We ask the shop; the CA decides.</p>
            </div>
            <div className="min-w-0 lg:col-start-1 lg:row-start-2 lg:self-start">
              <div className="flex min-h-12 flex-col gap-3 sm:flex-row sm:items-center">
                <a href={OPEN_HREF} className={primary}>Open the CA's day</a>
              </div>
              <p className="mt-4 text-sm text-gray-600">No sign-in. All data is fictional and the GST portal is simulated.</p>
            </div>
            <div className="min-w-0 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:self-center">
              {all === null ? <div className={`skeleton mx-auto h-[340px] w-full max-w-md rounded-3xl ${CARD}`} aria-hidden="true" />
                : a && <Counter a={a} />}
            </div>
          </div>
        </section>

        {all?.length !== 0 && <Languages all={all} lang={a?.lang ?? lang} pick={pick} />}

        <section id="how" aria-labelledby="how-h" className="scroll-mt-16 bg-gray-900 text-white">
          <div className={`${wrap} py-16 sm:py-20`}>
            <h2 id="how-h" className="serif text-4xl font-bold sm:text-5xl">One invoice, three places</h2>
            {a ? <Journey a={a} choice={choice} setChoice={setChoice} /> : all === null ? <div className="skeleton mt-8 h-64 rounded" aria-hidden="true" />
              : <p className="mt-8 min-h-64">The sample invoice could not be loaded. Reload to try again.</p>}
            {a && href && <p className="py-4"><a href={href} className="inline-flex min-h-12 items-center rounded-lg bg-white px-5 font-semibold text-accent-900 hover:bg-accent-100">Follow invoice {a.invoice_no}</a></p>}
            <p className="border-t border-white/25 pt-5 text-accent-100">
              The same case handles a wrong amount, a supplier who has not filed, or a cancelled registration. Messages go out in {LANGUAGES.length} languages:{' '}
              {Object.entries(NAMES).map(([code, name], i) => <React.Fragment key={code}>{i > 0 && ', '}<span lang={tag(code)}>{name}</span></React.Fragment>)}.
            </p>
          </div>
        </section>

        {a && <Asks key={a.lang} a={a} />}

        <Numbers onProof={() => setProof(true)} />

        <section aria-labelledby="try-h" className="bg-accent-900 text-white">
          <div className={`${wrap} flex flex-col items-start gap-5 py-14 md:flex-row md:items-center md:justify-between`}>
            <div>
              <h2 id="try-h" className="serif text-3xl font-bold">Run a month of a sample CA practice: 15 clients across 13 states.</h2>
              <p className="mt-1 text-accent-100">The demo guide points at the next button at every step.</p>
            </div>
            <a href={OPEN_HREF} className="inline-flex min-h-12 shrink-0 items-center gap-2 rounded-lg bg-white px-5 font-semibold text-accent-900 hover:bg-accent-100">
              Open the CA's day
            </a>
          </div>
        </section>
      </main>
      <footer className={`${wrap} py-6 text-sm text-gray-600`}>Vouchsafe prepares. A person approves and files. It never moves money.</footer>
      {proof && <Proof onClose={() => setProof(false)} />}
    </div>
  );
}
