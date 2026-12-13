import React, { useEffect, useReducer, useRef } from 'react';
import { Pause, Play } from 'lucide-react';
import { NAMES, Phone, tag } from './Landing';
import { PHASES, line } from './phases';
import { STEP_MS, desk, initial, playing } from './deskPlayer';
import { Answer, Approval, Decide, Message, Record, Table } from './deskParts';

// The landing's case desk: one bill stays put while the five steps of its case play beside it, one every few seconds.
// Hover, focus, a hidden tab or a click stops the play; the visitor's own click holds a step until they press play.
export default function Desk({ b, a, bill, all, pick, choice, setChoice }) {
  const [s, send] = useReducer(desk, undefined, () => initial(matchMedia('(prefers-reduced-motion: reduce)').matches));
  const root = useRef(null);
  useEffect(() => { const t = setInterval(() => send({ type: 'tick' }), STEP_MS); return () => clearInterval(t); }, []);
  useEffect(() => {
    const seen = () => send({ type: 'hidden', on: document.hidden });
    document.addEventListener('visibilitychange', seen);
    return () => document.removeEventListener('visibilitychange', seen);
  }, []);
  useEffect(() => { send({ type: 'case' }); }, [b.kind]);

  // each language is a different client served in it, with its own bill: said, so the amount changing is expected
  const langs = b.kind === 'W1' && all?.length > 1 ? all : null;
  const panes = [
    <Record b={b} />,
    <Message b={b} />,
    <div className="grid gap-3"><Message b={b} /><Approval b={b} /></div>,
    <div className="grid gap-3">
      {b.kind === 'W1' && a ? <Phone a={a} choice={choice} setChoice={setChoice} /> : <Answer b={b} a={a} />}
      {langs && (
        <div>
          <label className="flex items-center gap-2 text-sm font-semibold text-gray-600">A shop that speaks
            <select className="form-input-base min-h-11" value={b.lang} onChange={(e) => pick(e.target.value)} lang={tag(b.lang)}>
              {langs.map((x) => <option key={x.lang} value={x.lang} lang={tag(x.lang)}>{NAMES[x.lang] ?? x.lang} · {x.client}</option>)}
            </select>
          </label>
          <p className="mt-1 text-sm text-gray-600">Each language is a different shop with its own bill, so the invoice and amount change.</p>
        </div>
      )}
      {b.kind !== 'W1' && <Decide b={b} />}
    </div>,
    <Table b={b} />,
  ];
  const p = PHASES[s.step];
  return (
    <section ref={root} aria-label="One case, step by step" className="desk"
             onPointerEnter={() => send({ type: 'hover', on: true })} onPointerLeave={() => send({ type: 'hover', on: false })}
             onFocus={() => send({ type: 'focus', on: true })}
             onBlur={(e) => { if (!root.current.contains(e.relatedTarget)) send({ type: 'focus', on: false }); }}>
      <div className="flex items-start gap-2">
        <ol className="desk-rail">
          {PHASES.map((x, i) => (
            <li key={x.id}>
              <button type="button" aria-current={i === s.step ? 'step' : undefined} className="desk-step" onClick={() => send({ type: 'go', step: i })}>
                <span className="tabular-nums">{i + 1}</span><span className="desk-title"> {x.title}</span>
              </button>
            </li>
          ))}
          <span className="desk-marker" style={{ transform: `translateX(${s.step * 100}%)` }} aria-hidden="true" />
        </ol>
        <button type="button" className="desk-play" aria-label={playing(s) ? 'Pause the steps' : 'Play the steps'} onClick={() => send({ type: 'toggle' })}>
          {playing(s) ? <Pause className="h-4 w-4" aria-hidden="true" /> : <Play className="h-4 w-4" aria-hidden="true" />}
        </button>
      </div>
      <div className="desk-stage">
        <div className="desk-bill">{bill}</div>
        <div className="desk-panes">
          {panes.map((pane, i) => (
            <div key={PHASES[i].id} className="desk-pane" data-state={i === s.step ? 'on' : i < s.step ? 'before' : 'after'} inert={i !== s.step}>{pane}</div>
          ))}
        </div>
      </div>
      <p className="mt-3 text-lg font-semibold sm:hidden">{p.title}</p>
      <p className="mt-3 text-base leading-snug">{line(p, 'fix', b.kind)}</p>
      <p className="mt-1 text-sm text-gray-600">Who acts: {line(p, 'who', b.kind)}</p>
    </section>
  );
}
