import React from 'react';
import { Check, X } from 'lucide-react';
import { rupees } from '../case/caseWords';
import { CHOICE, DOCUMENT } from '../../status';
import { day, tag } from './Landing';
import { PHASES, line } from './phases';

// The landing film: five phases of words on the left, and on the right one bill with the pieces of the app that happen
// around it. On a wide screen with motion allowed the right side stays in view and filmTimeline.js plays it with the
// scroll; elsewhere each phase shows a still of its last frame under its words. Every figure comes from the case.

const book = (b) => ({
  W1: [["Shop's books", false, 'No bill'], ['GSTR-2B', true, `GST ${rupees(b.tax)}`]],
  W2: [["Shop's books", true, `GST ${rupees(b.amount)}`], ['GSTR-2B', false, b.problem === 'missing_in_2b' ? 'Not reported' : 'Reported differently']],
  W3: [["Shop's books", true, `${b.bills?.length} bill${b.bills?.length === 1 ? '' : 's'}`], ['Registration', false, `Cancelled from ${day(b.effective_from)}`]],
}[b.kind]);
const figure = (b) => ({ W1: ['GST on it', b.tax], W2: ['GST held back', b.amount], W3: ['GST at risk', b.amount] }[b.kind]);
const shortHash = (h) => `${h.slice(0, 10)}…${h.slice(-6)}`;
const firstSentence = (s) => s.split(/(?<=\.)\s/)[0];
// shortcut: a generated clip stands in for the drawn film while we try it out; set to null to play the drawn film again
const PLACEHOLDER = { src: '/landing/film-placeholder.mp4', poster: '/landing/film-placeholder.jpg' };

// the two sides, the wrong one lit with a cross and words (never colour alone)
function Record({ b }) {
  return (
    <div className="film-card grid gap-2">
      <p className="text-xs font-semibold text-gray-600">Shop's books and the GST portal (simulated)</p>
      {book(b).map(([side, ok, what]) => (
        <p key={side} className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${ok ? 'bg-accent-50' : 'bg-amber-100 font-semibold text-amber-800'}`}>
          <span className="font-semibold">{side}</span>
          <span className="ml-auto flex items-center gap-1.5">{ok ? <Check className="h-4 w-4" aria-hidden="true" /> : <X className="h-4 w-4" aria-hidden="true" />}{what}</span>
        </p>
      ))}
    </div>
  );
}

function Count({ b }) {
  const [label, value] = figure(b);
  return (
    <div className="film-card">
      <p className="text-xs font-semibold text-gray-600">{label}</p>
      <p className="serif text-4xl font-bold tabular-nums" data-count={value}>{rupees(value)}</p>
    </div>
  );
}

// the drafted words, in the bill's language, with the figure the guard checks marked
function Message({ b }) {
  const at = b.text.indexOf(b.guard.real);
  const words = at < 0 ? b.text : <>{b.text.slice(0, at)}<mark data-piece="guard" className="film-guard">{b.guard.real}</mark>{b.text.slice(at + b.guard.real.length)}</>;
  return (
    <div className="film-card film-message">
      <p className="text-xs text-gray-600">To <span className="font-semibold text-gray-900">{b.to.split(' (')[0]}</span></p>
      <p lang={tag(b.lang)} className="mt-1 line-clamp-6 whitespace-pre-line text-sm leading-[1.7] [overflow-wrap:anywhere]">{words}</p>
    </div>
  );
}

function Approval({ b }) {
  return (
    <div className="film-card grid gap-2">
      <div className="h-2 overflow-hidden rounded-full bg-accent-100"><div data-piece="hold" className="h-full w-full origin-left bg-accent-700" /></div>
      <p className="flex items-center justify-between gap-3 text-xs">
        <span><span className="text-gray-600">Fingerprint </span><span className="font-mono font-semibold">{shortHash(b.sha256)}</span></span>
        <span data-piece="approved" className="stamp shrink-0">Approved</span>
      </p>
    </div>
  );
}

// what comes back: the shop's reply (W1), the portal checked each day (W2), or the evidence gathered (W3)
function Answer({ b, a }) {
  if (b.kind === 'W1') return (
    <div className="handset w-56"><div className="screen grid gap-2">
      <p lang={tag(b.lang)} className="mr-4 line-clamp-3 rounded-2xl rounded-tl-sm bg-white px-3 py-2 text-xs leading-[1.6]">{b.text}</p>
      <p lang={tag(b.lang)} className="ml-6 rounded-2xl rounded-tr-sm bg-accent-100 px-3 py-2 text-sm font-semibold leading-[1.6]">{(a ?? b).replies.never_ordered}</p>
    </div></div>
  );
  if (b.kind === 'W2') return (
    <ol className="film-card grid gap-1.5 text-sm">
      {b.later.timeline.filter((e) => ['supplier.messaged', 'portal.checked', 'case.closed'].includes(e.kind)).map((e, i) => (
        <li key={i} className="flex gap-2"><span className="font-mono text-gray-600">{i + 1}.</span><span className="line-clamp-2">{e.summary}</span></li>
      ))}
    </ol>
  );
  return (
    <ul className="film-card grid gap-1.5 text-sm">
      {b.evidence.map((d) => (
        <li key={d.doc} className="flex items-center gap-2">
          {d.have === d.of ? <Check className="h-4 w-4 shrink-0" aria-hidden="true" /> : <X className="h-4 w-4 shrink-0" aria-hidden="true" />}
          <span>{DOCUMENT[d.doc] ?? d.doc}</span><span className="ml-auto text-gray-600">{d.have} of {d.of}</span>
        </li>
      ))}
    </ul>
  );
}

// the CA's turn: the choices the real record allows, none picked (the CA decides, not the film); W2 needs none
function Decide({ b }) {
  const d = b.later.decision;
  if (!d) return <p className="film-card flex items-start gap-2 text-sm font-semibold"><Check className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />{firstSentence(b.later.outcome)}</p>;
  return (
    <div className="film-card">
      <p className="text-xs font-semibold text-gray-600">The CA's choices</p>
      <ul className="mt-2 flex flex-wrap gap-1.5">{d.options.map((o) => <li key={o} className="rounded-full border border-gray-400 bg-white px-2.5 py-1 text-xs font-semibold">{CHOICE[o] ?? o}</li>)}</ul>
    </div>
  );
}

// GSTR-3B Table 4 for the client, this bill's line lit
function Table({ b }) {
  const g = b.later.gstr3b, mine = b.kind === 'W1' ? 'On the portal, no bill' : 'Held back';
  return (
    <div className="film-card">
      <p className="text-xs text-gray-600">{b.client} · GSTR-3B Table 4, ready to claim</p>
      <p className="serif text-3xl font-bold tabular-nums">{rupees(g.ready)}</p>
      <dl className="mt-2 divide-y divide-gray-200 border-t border-gray-200 text-sm">
        {g.not_in_4a.map((l) => (
          <div key={l.line} data-mine={l.line === mine || undefined} className={`flex justify-between gap-3 py-1.5 ${l.line === mine ? 'rounded bg-amber-100 px-2 font-semibold' : ''}`}>
            <dt>{l.line}</dt><dd className="tabular-nums">{rupees(l.gst)}, {l.bills} bill{l.bills === 1 ? "" : "s"}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-sm font-semibold">A person files.</p>
    </div>
  );
}

// a phase's last frame, for a phone and for less motion: sharp and still
function Still({ id, b, a, bill }) {
  const parts = {
    find: [<div key="b" className="max-w-xs">{bill}</div>, <Record key="r" b={b} />],
    ask: [<Message key="m" b={b} />],
    approve: [<Message key="m" b={b} />, <Approval key="h" b={b} />],
    answer: [<Answer key="a" b={b} a={a} />, <Decide key="d" b={b} />],
    file: [<Table key="t" b={b} />],
  }[id];
  return <div className="phase-still mt-8 grid max-w-md gap-4" aria-hidden="true">{parts}</div>;
}

export default function FilmStage({ b, a, bill }) {
  return (
    <section id="film" aria-label="What Vouchsafe does, in five steps" className="film" data-kind={b.kind} data-lang={b.lang}>
      <div className="film-words">
        {PHASES.map((p, i) => (
          <article key={p.id} id={p.id} aria-labelledby={`${p.id}-h`} className="phase">
            <div className="phase-text">
              <p className="text-sm font-semibold text-accent-700">{i + 1}. {p.title}</p>
              <h2 id={`${p.id}-h`} className="serif mt-3 text-4xl font-bold leading-tight sm:text-5xl">{line(p, 'problem', b.kind)}</h2>
              <p className="mt-4 text-lg leading-relaxed">{line(p, 'fix', b.kind)}</p>
              <p className="mt-3 text-sm text-gray-600">Who acts: {line(p, 'who', b.kind)}</p>
            </div>
            <Still id={p.id} b={b} a={a} bill={bill} />
          </article>
        ))}
      </div>
      <div className="film-layer" aria-hidden="true">
        {PLACEHOLDER ? <video className="film-video" src={PLACEHOLDER.src} poster={PLACEHOLDER.poster} autoPlay muted loop playsInline preload="none" /> : (
        <div className="film-canvas">
          <div data-piece="table" className="film-at-table"><Table b={b} /></div>
          <div data-piece="record" className="film-at-record"><Record b={b} /></div>
          <div data-piece="link" className="film-link" />
          <div data-piece="count" className="film-at-count"><Count b={b} /></div>
          <div data-piece="message" className="film-at-message"><Message b={b} /></div>
          <div data-piece="approval" className="film-at-approval"><Approval b={b} /></div>
          <div data-piece="answer" className="film-at-answer"><Answer b={b} a={a} /></div>
          <div data-piece="decide" className="film-at-decide"><Decide b={b} /></div>
          <div data-bill className="film-at-bill">{bill}</div>
        </div>
        )}
      </div>
    </section>
  );
}
