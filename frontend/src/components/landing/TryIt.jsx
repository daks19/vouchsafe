import React from 'react';
import { CaseFace, OPEN_HREF, Phone, primary, wrap } from './Landing';
import { PHASES } from './phases';
import { ApproveStep, CheckStep, DecideStep, DraftStep, Evidence, GuardStep, PrepareStep, ReadStep, SupplierDays } from './Steps';

// After the film: the same bill, hands on. Every part the film only shows can be tried here, in the film's order.
export default function TryIt({ b, a, all, pick, choice, setChoice, mine }) {
  const parts = {
    find: <div className="grid gap-6"><ReadStep b={b} /><CheckStep b={b} /></div>,
    ask: (
      <div className="grid gap-6 xl:grid-cols-2">
        <DraftStep key={b.case_id + b.lang} b={b} langs={b.kind === 'W1' && all?.length > 1 ? all.map((x) => x.lang) : null} pick={pick} />
        <GuardStep key={`g${b.case_id}${b.lang}`} b={b} />
      </div>
    ),
    approve: <ApproveStep key={b.case_id + b.lang} b={b} />,
    answer: (
      <div className="grid gap-6 xl:grid-cols-2 xl:items-start">
        {{ W1: <div className="max-w-sm"><Phone a={a} choice={choice} setChoice={setChoice} /></div>, W2: <SupplierDays b={b} />, W3: <Evidence b={b} /> }[b.kind]}
        <DecideStep key={b.case_id} b={b} face={b.kind === 'W1' && <div className="max-w-md"><CaseFace a={a} choice={choice} /></div>}
                    decision={b.kind === 'W1' && choice !== 'never_ordered' ? null : b.later.decision} />
      </div>
    ),
    file: (
      <div className="grid gap-6">
        <PrepareStep b={b} pack={mine && `#return-pack?client=${mine.id}`} />
        <div className="flex flex-wrap gap-3">
          {mine && <a href={`#case/${mine.id}/${encodeURIComponent(b.case_id)}`} className={primary}>Follow this case in the CA's day</a>}
          <a href={OPEN_HREF} className="inline-flex min-h-12 items-center rounded-lg border border-gray-400 px-5 font-semibold hover:bg-white">Open the prototype</a>
        </div>
      </div>
    ),
  };
  return (
    <section id="try" aria-labelledby="try-h" className="scroll-mt-16 border-t border-gray-300">
      <div className={`${wrap} py-14`}>
        <h2 id="try-h" className="serif text-4xl font-bold sm:text-5xl">Try it yourself</h2>
        <p className="mt-3 max-w-xl text-lg leading-relaxed">The same bill, hands on. Nothing you do here is sent or saved.</p>
        {PHASES.map((p, i) => (
          <div key={p.id} className="mt-10 border-t border-gray-300 pt-6">
            <h3 className="mb-5 text-lg font-semibold">{i + 1}. {p.title}</h3>
            {parts[p.id]}
          </div>
        ))}
      </div>
    </section>
  );
}
