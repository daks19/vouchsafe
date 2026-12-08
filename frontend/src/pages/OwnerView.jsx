import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Play } from 'lucide-react';
import { caseAction, confirmReadback, getOwner, ownerAudio } from '../api';
import LiveRegion from '../components/LiveRegion';
import { htmlLang } from '../status';

// The shop owner's screen, phone first: pick a language, one card per status, big Send / Don't send.
const OWN = { 'en-IN': 'English', 'hi-IN': 'हिन्दी', 'bn-IN': 'বাংলা', 'te-IN': 'తెలుగు', 'mr-IN': 'मराठी', 'ta-IN': 'தமிழ்',
              'gu-IN': 'ગુજરાતી', 'kn-IN': 'ಕನ್ನಡ', 'ml-IN': 'മലയാളം', 'od-IN': 'ଓଡ଼ିଆ', 'pa-IN': 'ਪੰਜਾਬੀ' };
const RUPEES = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2, minimumFractionDigits: 0 });
const leading = (lang) => (['hi-IN', 'mr-IN'].includes(lang) ? 'leading-[1.8]' : 'leading-normal');
const big = 'min-h-12 flex-1 rounded-xl px-4 py-3 text-lg font-bold disabled:opacity-50';
const saved = () => { try { return localStorage.getItem('vs-owner-lang'); } catch { return null; } };

export default function OwnerView() {
  const [lang, setLang] = useState(() => saved() ?? 'en-IN');
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState('');
  const player = useRef(null);
  const asked = useRef(0);  // only the latest answer counts: a slow one for the last language must not overwrite
  const load = useCallback(() => {
    const n = ++asked.current;
    return getOwner(lang).then((d) => { if (n === asked.current) { setData(d); setError(null); } })
      .catch((e) => { if (n === asked.current) setError(e.message); });
  }, [lang]);
  useEffect(() => { load(); }, [load]);

  const pick = (l) => { setLang(l); try { localStorage.setItem('vs-owner-lang', l); } catch { /* private window */ } };
  const label = (k) => { const x = data.labels[k]; return <span lang={htmlLang(x.lang)}>{x.text}</span>; };
  const act = async (fn, done) => {
    setBusy(true);
    try { await fn(); setSaid(data.labels[done].text); } catch (e) { setError(e.message); }
    await load();
    setBusy(false);
  };
  const listen = (card) => {
    player.current?.pause();
    player.current = new Audio(ownerAudio(card, lang));
    player.current.play().catch(() => setError('Could not play the audio. The words are on the card.'));
  };

  return (
    <main className="mx-auto max-w-md space-y-4 p-4 text-base">
      <h1 className="text-2xl font-bold text-gray-900 focus:outline-none">Owner view</h1>
      <div role="group" aria-label="Language" className="grid grid-cols-3 gap-2">
        {Object.entries(OWN).map(([code, name]) => (
          <button key={code} type="button" lang={htmlLang(code)} aria-pressed={lang === code} onClick={() => pick(code)}
                  className={`min-h-11 rounded-lg border px-2 py-2 text-base font-semibold ${lang === code ? 'border-accent-600 bg-accent-600 text-white' : 'border-gray-400 bg-white text-gray-900'}`}>
            {name}
          </button>
        ))}
      </div>
      <LiveRegion text={said} />
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</p>}
      {!data && !error && <p className="text-gray-600">Loading…</p>}
      {data?.cards.map((c) => (
        <section key={c.id} className="card space-y-3 p-4">
          {c.figure != null && <p className="text-4xl font-bold tabular-nums text-gray-900">{c.money ? RUPEES.format(c.figure) : c.figure}</p>}
          <div lang={htmlLang(c.lang)} className={`space-y-1 text-lg text-gray-900 ${leading(c.lang)}`}>
            {c.lines.map((line) => <p key={line}>{line}</p>)}
          </div>
          {c.note && <p className="text-sm text-gray-600">{c.note}</p>}
          {c.message && <p lang={htmlLang(c.message.lang)} className={`max-h-60 overflow-y-auto whitespace-pre-line rounded-lg border border-gray-300 bg-white p-3 [overflow-wrap:anywhere] ${leading(c.message.lang)}`} tabIndex={0}>{c.message.text}</p>}
          {data.audio
            ? <button type="button" onClick={() => listen(c.id)} className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-gray-400 px-4 font-semibold text-gray-900"><Play aria-hidden="true" className="h-4 w-4" />{label('listen')}</button>
            : <p className="text-sm text-gray-600">{label('transcript_only')}</p>}
          {c.case_id && (
            <div className="flex gap-3">
              <button type="button" disabled={busy} className={`${big} bg-accent-600 text-white`}
                      onClick={() => act(() => caseAction(c.case_id, 'approve', { approve: true, sha256: c.message.sha256 }), 'sent')}>{label('send')}</button>
              <button type="button" disabled={busy} className={`${big} border border-gray-400 bg-white text-gray-900`}
                      onClick={() => act(() => caseAction(c.case_id, 'approve', { approve: false, sha256: c.message.sha256 }), 'not_sent')}>{label('dont_send')}</button>
            </div>
          )}
          {c.id === 'readback' && (c.confirmed
            ? <p className="font-semibold text-emerald-800">{label('said_yes')}</p>
            : <button type="button" disabled={busy} className={`${big} w-full bg-accent-600 text-white`}
                      onClick={() => act(() => confirmReadback(c.message.sha256), 'said_yes')}>{label('yes')}</button>)}
        </section>
      ))}
    </main>
  );
}
