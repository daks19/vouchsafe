import { useEffect, useState } from 'react';
import { getSamples } from '../../api';

// Shared pieces of the landing (Tour.jsx): the sample question, the shop's phone, the CA's file.

// The main buttons open the CA's day across the whole sample practice, not one case.
export const OPEN_HREF = '#today';

// Every language a message can go out in (gstagent/language.py), by its own name.
export const NAMES = { 'en-IN': 'English', 'hi-IN': 'हिन्दी', 'bn-IN': 'বাংলা', 'te-IN': 'తెలుగు', 'mr-IN': 'मराठी', 'ta-IN': 'தமிழ்',
  'gu-IN': 'ગુજરાતી', 'kn-IN': 'ಕನ್ನಡ', 'ml-IN': 'മലയാളം', 'od-IN': 'ଓଡ଼ିଆ', 'pa-IN': 'ਪੰਜਾਬੀ' };
export const tag = (code) => code.slice(0, 2).replace('od', 'or');  // the HTML language tag: Odia is "or"

export const day = (iso) => new Date(`${iso}T00:00:00+05:30`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });

export const primary = 'inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-accent-800 px-5 font-semibold text-white hover:bg-accent-900';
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
