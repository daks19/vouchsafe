import React, { useEffect, useState } from 'react';
import { ArrowRight, BadgeCheck, Check, FileSearch, Mic, ShieldCheck, Store, UserRoundCheck, Volume2 } from 'lucide-react';
import { getProof } from '../api';
import Proof from './Proof';

// The same question the demo sends to the shop, in the translations recorded on 30 Nov 2026
// (docs/native-check-texts.md, message A); the reply is the answer word each message offers.
const ASK = {
  English: { lang: 'en', text: 'Chamundi Packaging invoice CP/7781 dated 01-10-2026 for ₹73,160 is on the GST portal, but we have no bill for it. Did this order arrive? Reply: arrived, still coming, or never ordered.', reply: 'Arrived.' },
  'हिन्दी': { lang: 'hi', text: 'चामुंडी पैकेजिंग का इनवॉइस CP/7781 दिनांक 01-10-2026, ₹73,160 का, GST पोर्टल पर दिख रहा है, लेकिन हमारे पास इसका कोई bill नहीं है। क्या यह ऑर्डर आ गया है? जवाब दें: आया, अभी आ रहा है, या कभी ऑर्डर नहीं किया।', reply: 'आया।' },
  'தமிழ்': { lang: 'ta', text: 'Chamundi Packaging இன் CP/7781 தேதியிட்ட 01-10-2026 க்கான ₹73,160 மதிப்புள்ள invoice GST portal-லில் உள்ளது, ஆனால் எங்களிடம் இதற்கான bill இல்லை. இந்த order வந்துவிட்டதா? பதில் அளிக்கவும்: வந்துவிட்டது, இன்னும் வருகிறது, அல்லது order செய்யப்படவில்லை.', reply: 'வந்துவிட்டது.' },
  'ಕನ್ನಡ': { lang: 'kn', text: 'ಚಾಮುಂಡಿ ಪ್ಯಾಕೇಜಿಂಗ್ ಅವರ ಇನ್ವಾಯ್ಸ್ CP/7781, ದಿನಾಂಕ 01-10-2026, ಮೊತ್ತ ₹73,160 GST ಪೋರ್ಟಲ್‌ನಲ್ಲಿದೆ, ಆದರೆ ನಮ್ಮ ಬಳಿ ಇದರ ಬಿಲ್ ಇಲ್ಲ. ಈ ಆರ್ಡರ್ ಬಂದಿದೆಯಾ? ದಯವಿಟ್ಟು ಉತ್ತರಿಸಿ: ಬಂದಿದೆ, ಇನ್ನೂ ಬರುತ್ತಿದೆ, ಅಥವಾ ಆರ್ಡರ್ ಮಾಡಿಲ್ಲ.', reply: 'ಬಂದಿದೆ.' },
};
// Every language a message can go out in (gstagent/language.py), by its own name.
const LANGUAGES = ['English', 'हिन्दी', 'বাংলা', 'తెలుగు', 'मराठी', 'தமிழ்', 'ગુજરાતી', 'ಕನ್ನಡ', 'മലയാളം', 'ଓଡ଼ିଆ', 'ਪੰਜਾਬੀ'];

const PEOPLE = [
  [Store, 'The shop', 'Staff who received the goods get one short question on their phone, in their language, with a voice note. They answer out loud.'],
  [UserRoundCheck, 'The owner', 'Approves every message before it goes, and hears what is being filed in their name before the CA files it.'],
  [BadgeCheck, 'The CA', 'Gets each mismatch with the answers and the evidence, and makes the call. Vouchsafe never files or pays.'],
];
const STEPS = [
  ['Bills meet the portal', 'Bill photos and the purchase register are matched to GSTR-2B by tested rule cards.'],
  ['A mismatch becomes a case', 'Missing bill, wrong amount, supplier not filed, registration cancelled: each one is a case with its deadline.'],
  ['The right person is asked', 'On Telegram, in their own language, by voice. Their reply moves the case on.'],
  ['A person decides', 'The owner approves, the CA decides in IMS. Every step is kept as evidence.'],
];

function Phone() {
  const names = Object.keys(ASK);
  const [lang, setLang] = useState('தமிழ்');
  const [shown, setShown] = useState(0);
  useEffect(() => {
    setShown(0);
    const ts = [1, 2, 3].map((n) => setTimeout(() => setShown(n), n * 900));
    return () => ts.forEach(clearTimeout);
  }, [lang]);
  const a = ASK[lang];
  const show = (n) => (shown >= n ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-2') + ' transition duration-500 motion-reduce:opacity-100 motion-reduce:translate-y-0';
  return (
    <div className="w-full max-w-[360px] justify-self-center">
      <div role="group" aria-label="Show the question in" className="mb-3 flex flex-wrap justify-center gap-1.5">
        {names.map((n) => (
          <button key={n} type="button" onClick={() => setLang(n)} aria-pressed={n === lang}
                  className={`rounded-full px-3 py-1 text-sm font-semibold ${n === lang ? 'bg-accent-700 text-white' : 'bg-white text-gray-700 border border-gray-200 hover:border-gray-300'}`}>
            {n}
          </button>
        ))}
      </div>
      <figure className="rounded-[2rem] border-[6px] border-gray-800 bg-gray-800 shadow-xl" aria-label="A question to shop staff, and their reply">
        <div className="rounded-t-[1.6rem] bg-[#1F5E57] px-4 py-3 text-white">
          <p className="text-sm font-semibold leading-tight">Manju · receives goods at the shop</p>
          <p className="text-xs text-emerald-100">Telegram · sample shop, fictional bill</p>
        </div>
        <ol className="min-h-[340px] space-y-2 rounded-b-[1.6rem] bg-[#ECE5DA] px-3 py-4">
          <li className="flex justify-end">
            <div className="max-w-[88%] rounded-2xl rounded-tr-sm bg-[#D7F2DA] px-3 py-2 text-sm text-gray-900 shadow-sm">
              <p lang={a.lang} className="[overflow-wrap:anywhere]">{a.text}</p>
              <p className="mt-1 flex items-center justify-end gap-1 text-[11px] text-gray-500"><Volume2 className="h-3 w-3" aria-hidden="true" />voice note · 10:42</p>
            </div>
          </li>
          <li className={`flex justify-start ${show(1)}`}>
            <div className="rounded-2xl rounded-tl-sm bg-white px-3 py-2 text-sm text-gray-900 shadow-sm">
              <p lang={a.lang}>{a.reply}</p>
              <p className="mt-1 flex items-center justify-end gap-1 text-[11px] text-gray-500"><Mic className="h-3 w-3" aria-hidden="true" />voice reply, transcribed · 10:44</p>
            </div>
          </li>
          <li className={`text-center ${show(2)}`}><span className="inline-block rounded-full bg-white/80 px-3 py-1 text-xs font-semibold text-gray-700">Read as: arrived. Vouchsafe asks for the bill photo</span></li>
          <li className={`text-center ${show(3)}`}><span className="inline-flex items-center gap-1 rounded-full bg-emerald-700 px-3 py-1 text-xs font-semibold text-white"><Check className="h-3 w-3" aria-hidden="true" />Bill photo received and matched</span></li>
        </ol>
      </figure>
    </div>
  );
}

function Numbers({ onProof }) {
  const [p, setP] = useState(null);
  useEffect(() => { getProof().then(setP).catch(() => {}); }, []);
  const s = p?.accuracy?.standard, h = p?.accuracy?.hard;
  const tiles = p ? [
    s && [`${s.silent_errors} of ${s.bills}`, 'silent errors on printed bill photos', `${s.fields_right} of ${s.fields} fields read right`],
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
export default function Landing({ onOpen }) {
  const [proof, setProof] = useState(false);
  useEffect(() => {  // reveal each marked block once it scrolls into view
    const els = document.querySelectorAll('[data-reveal], .reveal-group');
    if (!('IntersectionObserver' in window)) { els.forEach((e) => e.classList.add('is-in')); return undefined; }
    const io = new IntersectionObserver((seen) => seen.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); }
    }), { rootMargin: '0px 0px -8% 0px' });
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, []);
  const open = (
    <button type="button" onClick={onOpen}
            className="inline-flex items-center gap-2 rounded-lg bg-accent-700 px-5 py-3 font-semibold text-white shadow-sm hover:-translate-y-0.5 hover:bg-accent-800 hover:shadow-accent">
      Open the demo<ArrowRight className="h-4 w-4" aria-hidden="true" />
    </button>
  );
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-gray-200 bg-white/90 backdrop-blur">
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
          <button type="button" onClick={onOpen} className="rounded-lg bg-accent-700 px-3 py-2 text-sm font-semibold text-white hover:bg-accent-800">Open the demo</button>
        </nav>
      </header>

      <main id="top">
        <div className="hero-glow">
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
              <a href="#proof" className="inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-5 py-3 font-semibold text-gray-800 hover:border-gray-400">See the numbers</a>
            </div>
            <p className="flex items-center gap-1.5 text-sm text-gray-500"><ShieldCheck className="h-4 w-4" aria-hidden="true" />Sample shop, fictional data, no sign-in. The GST portal is simulated.</p>
          </div>
          <div className="animate-float"><Phone /></div>
        </section>
        </div>

        <section aria-labelledby="people-h" className="border-y border-gray-200 bg-white">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 id="people-h" data-reveal className="text-2xl font-display font-bold text-gray-900 sm:text-3xl">Three people, one case</h2>
            <div className="reveal-group mt-6 grid gap-4 md:grid-cols-3">
              {PEOPLE.map(([Icon, title, text]) => (
                <div key={title} className="rounded-xl border border-gray-200 p-5">
                  <span aria-hidden="true" className="grid h-10 w-10 place-items-center rounded-lg bg-accent-100 text-accent-700"><Icon className="h-5 w-5" /></span>
                  <h3 className="mt-3 font-semibold text-gray-900">{title}</h3>
                  <p className="mt-1 text-sm text-gray-600">{text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="how" aria-labelledby="how-h" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 id="how-h" data-reveal className="text-2xl font-display font-bold text-gray-900 sm:text-3xl">How a case moves</h2>
          <ol className="reveal-group mt-6 grid gap-4 md:grid-cols-4">
            {STEPS.map(([title, text], i) => (
              <li key={title} className="card p-5">
                <span className="grid h-8 w-8 place-items-center rounded-full bg-accent-700 text-sm font-bold text-white tabular-nums">{i + 1}</span>
                <h3 className="mt-3 font-semibold text-gray-900">{title}</h3>
                <p className="mt-1 text-sm text-gray-600">{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="languages" aria-labelledby="lang-h" className="border-y border-gray-200 bg-white">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 id="lang-h" data-reveal className="text-2xl font-display font-bold text-gray-900 sm:text-3xl">Every message in the reader's own language</h2>
            <p className="mt-2 max-w-2xl text-gray-600">Each person picks their language once. Text and voice notes go out in it, and every translation is checked to carry exactly the same figures as the English.</p>
            <ul className="reveal-group mt-6 flex flex-wrap gap-2">
              {LANGUAGES.map((l) => <li key={l} className="rounded-full border border-gray-200 bg-[#F7F8F5] px-4 py-2 text-lg text-gray-900">{l}</li>)}
            </ul>
          </div>
        </section>

        <Numbers onProof={() => setProof(true)} />

        <section className="bg-accent-900 text-white">
          <div className="mx-auto flex max-w-6xl flex-col items-start gap-4 px-4 py-14 sm:px-6 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-2xl font-display font-bold">Walk a month of a real-looking shop in five minutes.</h2>
              <p className="mt-1 text-accent-100">The demo guide points at the next button at every step.</p>
            </div>
            <button type="button" onClick={onOpen} className="inline-flex items-center gap-2 rounded-lg bg-white px-5 py-3 font-semibold text-accent-900 hover:bg-accent-50">
              Open the demo<ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </section>
      </main>
      <footer className="mx-auto max-w-6xl px-4 py-6 text-sm text-gray-500 sm:px-6">Vouchsafe prepares. A person approves and files. It never moves money.</footer>
      {proof && <Proof onClose={() => setProof(false)} />}
    </div>
  );
}
