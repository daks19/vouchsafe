import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Play, Send } from 'lucide-react';
import { caseAction, confirmReadback, getOwner, ownerAudio, sendNote } from '../../api';
import LiveRegion from '../../components/ui/LiveRegion';
import { htmlLang } from '../../status';
import { nameOf } from '../../components/case/caseWords';

// The shop owner's screen, phone first: the message to sign with big Send / Don't send, then the month in a short ledger.
const OWN = { 'en-IN': 'English', 'hi-IN': 'हिन्दी', 'bn-IN': 'বাংলা', 'te-IN': 'తెలుగు', 'mr-IN': 'मराठी', 'ta-IN': 'தமிழ்',
              'gu-IN': 'ગુજરાતી', 'kn-IN': 'ಕನ್ನಡ', 'ml-IN': 'മലയാളം', 'od-IN': 'ଓଡ଼ିଆ', 'pa-IN': 'ਪੰਜਾਬੀ' };
const RUPEES = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2, minimumFractionDigits: 0 });
const leading = (lang) => (['hi-IN', 'mr-IN'].includes(lang) ? 'leading-[1.8]' : 'leading-normal');
const KEY = 'vs-owner-lang';
const rank = (c) => (c.case_id ? 0 : c.id === 'readback' ? 1 : 2);  // drafts to send first, then the read-back, then the status
const big = 'min-h-14 flex-1 rounded-xl px-4 py-3 text-lg font-bold disabled:opacity-50';
const yes = `${big} bg-accent-800 text-white`;

export default function OwnerView({ demo }) {
  // null: the saved language, which the server knows; a pick is kept for this tab only
  const [lang, setLangState] = useState(() => sessionStorage.getItem(KEY));
  const setLang = (l) => { if (l) sessionStorage.setItem(KEY, l); else sessionStorage.removeItem(KEY); setLangState(l); setNoteSent(null); };  // the stamp belongs to the note in the language it went out in
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState('');
  const [noteSent, setNoteSent] = useState(null);  // how the morning note went out, stamped on screen
  const [done, setDone] = useState(null);  // what the last press did: it stays on screen, stamped
  const player = useRef(null);
  const asked = useRef(0);  // only the latest answer counts: a slow one for the last language must not overwrite
  const load = useCallback(() => {
    const n = ++asked.current;
    return getOwner(lang).then((d) => { if (n === asked.current) { setData(d); setError(null); } })
      .catch((e) => { if (n === asked.current) setError(e.message); });
  }, [lang]);
  useEffect(() => { load(); }, [load]);

  const pick = setLang;
  const shown = lang ?? data?.lang;
  const label = (k) => { const x = data.labels[k]; return <span lang={htmlLang(x.lang)}>{x.text}</span>; };
  const act = async (fn, key, bill) => {
    setBusy(true);
    setDone(null);
    try { await fn(); setSaid(data.labels[key].text); if (bill) setDone({ key, bill }); } catch (e) { setError(e.message); }
    await load();
    setBusy(false);
  };
  const listen = (card) => {
    player.current?.pause();
    player.current = new Audio(ownerAudio(card, shown));
    player.current.play().catch(() => setError('Could not play the audio. The words are on the card.'));
  };

  const listenButton = (c) => data.audio && (
    <button type="button" onClick={() => listen(c.id)} className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-gray-400 bg-white px-4 font-semibold text-gray-900"><Play aria-hidden="true" className="h-4 w-4" />{label('listen')}</button>
  );
  // a card's figure is part of its sentence: shown there once, large, not again beside it
  const marked = (line, c) => {
    if (c.figure == null) return line;
    const f = c.money ? RUPEES.format(c.figure) : String(c.figure);
    const alone = new RegExp(`(?<![\\d,.-])${f.replaceAll('.', '\\.')}(?![\\d,-]|\\.\\d)`);  // not inside a date or a form's name
    return line.split(alone).map((part, i) => (
      <React.Fragment key={i}>{i > 0 && <strong className={`font-bold tabular-nums ${c.late ? 'text-[var(--stamp)]' : 'text-accent-800'}`}>{f}</strong>}{part}</React.Fragment>
    ));
  };
  const words = (c) => (
    <div lang={htmlLang(c.lang)} className={`space-y-1 text-lg text-gray-900 ${leading(c.lang)}`}>
      {c.lines.map((line) => <p key={line}>{marked(line, c)}</p>)}
      {c.note && <p className="text-sm text-gray-600" lang="en">{c.note}</p>}
    </div>
  );
  // a draft is only shown to who can send it
  const cards = (data?.cards ?? []).filter((c) => data.can_send || !c.case_id).sort((a, b) => rank(a) - rank(b));
  const toSign = cards.filter((c) => rank(c) < 2), month = cards.filter((c) => rank(c) === 2);
  const drafts = toSign.filter((c) => c.case_id).length;

  // The paper to sign: which bill, who gets it, the exact words, then the two answers.
  const paper = (c, i) => {
    const bill = [c.invoice_no, c.supplier].filter(Boolean).join(' · ');
    return (
      <section key={c.id} className="space-y-3 rounded-2xl bg-[var(--counter)] p-3 sm:p-4">
        {words(c)}
        <div className="slip-wrap">
          <div className="slip">
            {c.case_id && (
              <div className="mb-2 border-b border-dashed border-gray-400 pb-2">
                <p className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <span className="font-mono text-base font-bold text-accent-700">{bill}</span>
                  {drafts > 1 && <span className="text-sm tabular-nums text-gray-600">{i + 1} / {drafts}</span>}
                </p>
                <p className="flex items-center gap-2 text-sm font-semibold text-gray-700">
                  <Send aria-hidden="true" className="h-4 w-4" />To {nameOf(c.message.to)} · <span lang={htmlLang(c.message.lang)}>{OWN[c.message.lang] ?? c.message.lang}</span>
                </p>
              </div>
            )}
            <p lang={htmlLang(c.message.lang)} className={`max-h-60 overflow-y-auto whitespace-pre-line text-lg [overflow-wrap:anywhere] ${leading(c.message.lang)}`} tabIndex={0}>{c.message.text}</p>
          </div>
        </div>
        {listenButton(c)}
        {c.case_id && (
          <div className="flex gap-3">
            <button type="button" disabled={busy} className={yes}
                    onClick={() => act(() => caseAction(c.case_id, 'approve', { approve: true, sha256: c.message.sha256 }), 'sent', bill)}>{label('send')}</button>
            <button type="button" disabled={busy} className={`${big} border border-gray-400 bg-white text-gray-900`}
                    onClick={() => act(() => caseAction(c.case_id, 'approve', { approve: false, sha256: c.message.sha256 }), 'not_sent', bill)}>{label('dont_send')}</button>
          </div>
        )}
        {c.id === 'readback' && (c.confirmed
          ? <p className="text-center"><span className="stamp stamp-done" lang={htmlLang(data.labels.said_yes.lang)}>{data.labels.said_yes.text}</span></p>
          : data.can_send && <button type="button" disabled={busy} className={`${yes} w-full`}
                    onClick={() => act(() => confirmReadback(c.message.sha256), 'said_yes')}>{label('yes')}</button>)}
      </section>
    );
  };

  return (
    <main className="mx-auto w-full max-w-2xl space-y-4 p-4 text-base sm:p-6">
      <h1 className="text-2xl font-bold text-gray-900 focus:outline-none">Owner view</h1>
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 font-semibold text-gray-900">Language
          <select value={shown ?? ''} onChange={(e) => pick(e.target.value === data?.saved_lang ? null : e.target.value)}
                  className="min-h-12 rounded-lg border border-gray-400 bg-white px-3 text-lg font-semibold">
            {Object.entries(OWN).map(([code, name]) => <option key={code} value={code} lang={htmlLang(code)}>{name}</option>)}
          </select>
        </label>
        {lang && data?.saved_lang && lang !== data.saved_lang && (
          <button type="button" lang={htmlLang(data.saved_lang)} onClick={() => pick(null)}
                  className="min-h-12 rounded-lg border border-gray-400 bg-white px-3 font-semibold text-gray-900">← {OWN[data.saved_lang]}</button>
        )}
      </div>
      {/* said before the first Send button, not after the last */}
      {demo && <p className="text-sm text-gray-600">Simulated: mock GST portal and fictional data.</p>}
      <LiveRegion text={said} />
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</p>}
      {!data && !error && <p className="text-gray-600">Loading…</p>}
      {data && done && (
        <div className="slip-wrap">
          <div className="slip flex flex-wrap items-center justify-between gap-3">
            <span className="font-mono text-base font-bold text-accent-700">{done.bill}</span>
            <span key={done.bill} className={`stamp stamp-in ${done.key === 'sent' ? 'stamp-done' : 'stamp-wait'}`} lang={htmlLang(data.labels[done.key].lang)}>{data.labels[done.key].text}</span>
          </div>
        </div>
      )}
      {toSign.map((c, i) => {
        if (!c.case_id || i === 0) return paper(c, i);
        // one draft open at a time: the rest wait, closed, each named by who it goes to
        return (
          <details key={c.id} className="group">
            <summary className="card flex min-h-12 cursor-pointer items-center gap-2 px-4 font-semibold text-gray-900 group-open:mb-2">
              <Send aria-hidden="true" className="h-4 w-4 shrink-0" /><span className="min-w-0 py-2">{nameOf(c.message.to)}{c.invoice_no && <span className="block font-mono text-sm text-accent-700">{c.invoice_no}</span>}</span><span className="ml-auto text-sm tabular-nums text-gray-600">{i + 1} / {drafts}</span>
            </summary>
            {paper(c, i)}
          </details>
        );
      })}
      {data && month.length > 0 && (
        <div className="card divide-y divide-gray-200">
          {month.map((c) => (
            <section key={c.id} className="space-y-2 p-4">{words(c)}
              {c.supplier && <p className="text-lg font-bold text-gray-900">{c.supplier}</p>}
              <div className="flex flex-wrap items-center gap-3">
              {listenButton(c)}
              {c.id === 'morning' && data.can_send && (noteSent
                ? <p className="text-sm font-semibold text-accent-800">Sent to the owner's phone ({noteSent}).</p>
                : <button type="button" disabled={busy} className="min-h-11 rounded-lg border border-gray-400 bg-white px-4 font-semibold text-gray-900"
                          onClick={() => act(async () => setNoteSent((await sendNote(shown, c.sha256)).sent), 'sent')}>Send this note to the owner's phone</button>)}
              </div>
            </section>
          ))}
        </div>
      )}
      {data && !data.audio && <p className="text-sm text-gray-600">{label('transcript_only')}</p>}
    </main>
  );
}
