import React, { useEffect, useState } from 'react';
import { ArrowRight, Check, FileSearch, Mic, ShieldCheck, Volume2 } from 'lucide-react';
import { getMyClients, getProof, getSamples } from '../api';
import Proof from './Proof';

// The main buttons open the CA's day across the whole sample practice, not one case.
const OPEN_HREF = '#today';

// Every language a message can go out in (gstagent/language.py), by its own name.
const NAMES = { 'en-IN': 'English', 'hi-IN': 'हिन्दी', 'bn-IN': 'বাংলা', 'te-IN': 'తెలుగు', 'mr-IN': 'मराठी', 'ta-IN': 'தமிழ்',
  'gu-IN': 'ગુજરાતી', 'kn-IN': 'ಕನ್ನಡ', 'ml-IN': 'മലയാളം', 'od-IN': 'ଓଡ଼ିଆ', 'pa-IN': 'ਪੰਜਾਬੀ' };
const LANGUAGES = Object.values(NAMES);
const tag = (code) => code.slice(0, 2).replace('od', 'or');  // the HTML language tag: Odia is "or"

const STEPS = [
  ['Bills meet the portal', 'Vouchsafe', 'Bill photos and the purchase register are matched to GSTR-2B by tested rule cards.'],
  ['A mismatch becomes a case', 'Vouchsafe', 'Missing bill, wrong amount, supplier not filed, registration cancelled: each one is a case with its deadline.'],
  ['The right person is asked', 'The shop or the supplier', 'On Telegram, in their own language, by voice. Their reply moves the case on.'],
  ['A person decides', 'The owner and the CA', 'The owner approves every message; the CA decides in IMS with the evidence. Vouchsafe never files or pays.'],
];

// Opens the phone's case in this visitor's own copy of the practice (client ids differ per copy); else the CA's day.
async function follow(e, a) {
  e.preventDefault();
  const c = await getMyClients().then((cs) => cs.find((x) => x.name === a.client)).catch(() => null);
  window.location.hash = c ? `#case/${c.id}/${encodeURIComponent(a.case_id)}` : OPEN_HREF;
}

// Each language tab: the first question a client of the sample practice served in that language asks its shop.
function Phone() {
  const [all, setAll] = useState([]);
  const [lang, setLang] = useState('en-IN');  // English first: no regional language is the default
  const [failed, setFailed] = useState(false);
  useEffect(() => { getSamples().then(setAll).catch(() => setFailed(true)); }, []);
  if (failed) return null;  // no samples (a folder of real cases, or an error): the page reads fine without the phone
  if (!all.length) return <div className="skeleton h-[480px] w-full max-w-[360px] justify-self-center rounded-[2rem]" aria-hidden="true" />;
  const a = all.find((x) => x.lang === lang) || all[0];
  const short = tag(a.lang);
  return (
    <div className="w-full max-w-[360px] justify-self-center">
      <div role="group" aria-label="Show the question in" className="mb-3 flex flex-wrap justify-center gap-1.5">
        {all.map((x) => (
          <button key={x.lang} type="button" onClick={() => setLang(x.lang)} aria-pressed={x.lang === a.lang}
                  className={`rounded-full px-3 py-1 text-sm font-semibold ${x.lang === a.lang ? 'bg-accent-700 text-white' : 'bg-white text-gray-700 border border-gray-200 hover:border-gray-300'}`}>
            <span lang={tag(x.lang)}>{NAMES[x.lang] ?? x.lang}</span>
          </button>
        ))}
      </div>
      <figure className="rounded-[2rem] border-[6px] border-gray-800 bg-gray-800 shadow-xl" aria-label="A question to shop staff, and their reply">
        <div className="rounded-t-[1.6rem] bg-[#1F5E57] px-4 py-3 text-white">
          <p className="text-sm font-semibold leading-tight">{a.to.replace(' (', ' · ').replace(')', '')}</p>
          <p className="text-xs text-emerald-100">Telegram · {a.client}, a fictional client</p>
        </div>
        <ol className="min-h-[340px] space-y-2 rounded-b-[1.6rem] bg-[#ECE5DA] px-3 py-4">
          <li className="flex justify-end">
            <div className="max-w-[88%] rounded-2xl rounded-tr-sm bg-[#D7F2DA] px-3 py-2 text-sm text-gray-900 shadow-sm">
              <p lang={short} className="[overflow-wrap:anywhere]">{a.text}</p>
              <p className="mt-1 flex items-center justify-end gap-1 text-[11px] text-gray-500"><Volume2 className="h-3 w-3" aria-hidden="true" />voice note · 10:42</p>
            </div>
          </li>
          <li className="flex justify-start">
            <div className="rounded-2xl rounded-tl-sm bg-white px-3 py-2 text-sm text-gray-900 shadow-sm">
              <p lang={short}>{a.reply}</p>
              <p className="mt-1 flex items-center justify-end gap-1 text-[11px] text-gray-500"><Mic className="h-3 w-3" aria-hidden="true" />voice reply, transcribed · 10:44</p>
            </div>
          </li>
          <li className="text-center"><span className="inline-block rounded-full bg-white/80 px-3 py-1 text-xs font-semibold text-gray-700">Read as: never ordered. Never rejected by itself</span></li>
          <li className="text-center"><span className="inline-flex items-center gap-1 rounded-full bg-emerald-700 px-3 py-1 text-xs font-semibold text-white"><Check className="h-3 w-3" aria-hidden="true" />Sent to the CA to decide in IMS</span></li>
        </ol>
      </figure>
      <p className="mt-2 text-center text-xs text-gray-600">Recorded translation, fictional bill</p>
      {a.case_id && <a href={OPEN_HREF} onClick={(e) => follow(e, a)} className="mt-3 flex min-h-10 items-center justify-center gap-1.5 rounded-lg border border-accent-700 bg-white px-4 font-semibold text-accent-700 hover:bg-accent-50">
        Follow this invoice<ArrowRight className="h-4 w-4" aria-hidden="true" /></a>}
    </div>
  );
}

function Numbers({ onProof }) {
  const [p, setP] = useState(null);
  useEffect(() => { getProof().then(setP).catch(() => {}); }, []);
  const s = p?.accuracy?.standard, h = p?.accuracy?.hard;
  const tiles = p ? [
    s && [`${s.silent_errors} of ${s.bills}`, 'silent errors on printed bill photos (the 40-photo standard set)', `${s.fields_right} of ${s.fields} fields read right`],
    h && [`${h.silent_errors} vs ${h.baseline_silent_errors ?? '—'}`, 'silent errors on 40 harder photos', 'with our checks, vs a plain AI reader'],
    [`${p.cards.length}`, 'rule cards with dates and citations', `${p.examples} worked examples, each run as a test`],
    [`${LANGUAGES.length}`, 'languages, text and voice', 'chosen by the person, never assumed'],
  ].filter(Boolean) : [];
  return (
    <section id="proof" aria-labelledby="proof-h" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <p className="text-xs font-bold uppercase tracking-[0.15em] text-accent-700">Measured, not promised</p>
      <h2 id="proof-h" className="mt-2 text-2xl font-display font-bold text-gray-900 sm:text-3xl">What you can check yourself</h2>
      <p className="mt-2 max-w-2xl text-gray-600">A silent error is a wrong field that nothing stopped. Every bill here is fictional; the numbers come from the code, live.</p>
      <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {(tiles.length ? tiles : [0, 1, 2, 3].map(() => null)).map((t, i) => (
          <div key={i} className="card p-5">
            {t ? (<><p className="text-3xl font-display font-bold text-gray-900 tabular-nums">{t[0]}</p>
                    <p className="mt-1 font-semibold text-gray-900">{t[1]}</p><p className="text-sm text-gray-600">{t[2]}</p></>)
               : <div className="skeleton h-20 rounded" aria-hidden="true" />}
          </div>
        ))}
      </div>
      <button type="button" onClick={onProof} className="mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-accent-700 underline">
        <FileSearch className="h-4 w-4" aria-hidden="true" />What is real and what is simulated
      </button>
    </section>
  );
}

// The first screen of the public demo: what Vouchsafe does, in ten seconds, then into the sample workspace.
export default function Landing() {
  const [proof, setProof] = useState(false);
  const open = (
    <a href={OPEN_HREF}
       className="inline-flex items-center gap-2 rounded-lg bg-accent-700 px-5 py-3 font-semibold text-white shadow-sm hover:bg-accent-800">
      Open the CA's day<ArrowRight className="h-4 w-4" aria-hidden="true" />
    </a>
  );
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-gray-200 bg-white">
        <nav className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6" aria-label="Main">
          <a href="#top" className="flex items-center gap-2">
            <span aria-hidden="true" className="grid h-8 w-8 place-items-center rounded-lg bg-accent-700 font-display font-bold text-white">V</span>
            <span className="font-display text-lg font-bold text-gray-900">Vouchsafe</span>
          </a>
          <div className="hidden items-center gap-5 text-sm font-medium text-gray-700 sm:flex">
            <a href="#how" className="hover:text-gray-900">How it works</a>
            <a href="#languages" className="hover:text-gray-900">Languages</a>
            <a href="#proof" className="hover:text-gray-900">Proof</a>
          </div>
          <a href={OPEN_HREF} className="rounded-lg bg-accent-700 px-3 py-2 text-sm font-semibold text-white hover:bg-accent-800">Open the CA's day</a>
        </nav>
      </header>

      <main id="top">
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-12 sm:px-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] lg:py-20">
          <div className="space-y-6 animate-fade-in-up">
            <p className="text-xs font-bold uppercase tracking-[0.15em] text-accent-700">GST input credit for small shops and their CA</p>
            <h1 className="text-4xl font-display font-bold leading-tight text-gray-900 sm:text-5xl">
              When the bills and the GST portal disagree, Vouchsafe asks the right person, in their language.
            </h1>
            <p className="max-w-xl text-lg text-gray-600">
              The shop answers by voice. The owner approves. The CA decides with the evidence in front of them.
              Vouchsafe prepares; a person files.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              {open}
              <a href="#cases" className="inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-5 py-3 font-semibold text-gray-800 hover:border-gray-400">Explore a client's cases</a>
            </div>
            <p className="flex items-center gap-1.5 text-sm text-gray-500"><ShieldCheck className="h-4 w-4" aria-hidden="true" />Sample shop, fictional data, no sign-in. The GST portal is simulated.</p>
          </div>
          <Phone />
        </section>

        <section id="how" aria-labelledby="how-h" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 id="how-h" className="text-2xl font-display font-bold text-gray-900 sm:text-3xl">How a case moves</h2>
          <ol className="mt-6 grid gap-4 md:grid-cols-4">
            {STEPS.map(([title, who, text], i) => (
              <li key={title} className="card p-5">
                <span className="grid h-8 w-8 place-items-center rounded-full bg-accent-700 text-sm font-bold text-white tabular-nums">{i + 1}</span>
                <h3 className="mt-3 font-semibold text-gray-900">{title}</h3>
                <p className="text-xs font-semibold text-accent-700">{who}</p>
                <p className="mt-1 text-sm text-gray-600">{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="languages" aria-labelledby="lang-h" className="border-y border-gray-200 bg-white">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 id="lang-h" className="text-2xl font-display font-bold text-gray-900 sm:text-3xl">Every message in the reader's own language</h2>
            <p className="mt-2 max-w-2xl text-gray-600">Each person picks their language once. Text and voice notes go out in it, and every translation is checked to carry exactly the same figures as the English.</p>
            <ul className="mt-6 flex flex-wrap gap-2">
              {LANGUAGES.map((l) => <li key={l} className="rounded-full border border-gray-200 bg-[#F7F8F5] px-4 py-2 text-lg text-gray-900">{l}</li>)}
            </ul>
          </div>
        </section>

        <Numbers onProof={() => setProof(true)} />

        <section className="bg-accent-900 text-white">
          <div className="mx-auto flex max-w-6xl flex-col items-start gap-4 px-4 py-14 sm:px-6 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-2xl font-display font-bold">Run a month of a sample CA practice: 15 clients across 13 states.</h2>
              <p className="mt-1 text-accent-100">The demo guide points at the next button at every step.</p>
            </div>
            <a href={OPEN_HREF} className="inline-flex items-center gap-2 rounded-lg bg-white px-5 py-3 font-semibold text-accent-900 hover:bg-accent-50">
              Open the CA's day<ArrowRight className="h-4 w-4" aria-hidden="true" />
            </a>
          </div>
        </section>
      </main>
      <footer className="mx-auto max-w-6xl px-4 py-6 text-sm text-gray-500 sm:px-6">Vouchsafe prepares. A person approves and files. It never moves money.</footer>
      {proof && <Proof onClose={() => setProof(false)} />}
    </div>
  );
}
