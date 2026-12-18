import React, { useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, X } from 'lucide-react';
import { getMode, getToday } from '../../api';
import { caseFromHash } from '../../pages/work/Today';
import { pickCases } from '../../guide';
import { QUICK_STEPS } from './quickSteps';

// The presenter's cue card for docs/DEMO.md: which case to open, which real button to press, what to say.
// It only opens a case and points at a button; the presenter still clicks it, so every approval stays a person's.
// No figures and no case ids here: each workflow's case is picked from Today across the practice (guide.js).
export const STEPS = [
  { title: 'The problem', say: 'A small shop buys from many suppliers. Each month the GST portal shows what they reported. When that and the shop’s bills disagree, the shop loses credit, or accepts a bill for goods that never came.' },
  { title: 'A bill photo', press: 'Add a bill photo', say: 'The shop sends a photo. The AI only reads it; unclear means blank, never a guess. Python checks the sums, and a tested rule says what is wrong. The model never works out a number.' },
  { title: 'W1: ask the shop', wf: 'W1', press: 'Approve as owner', say: 'This bill is on the portal, but the shop has no bill for it. The agent asks the person who receives goods, in their own language. The owner approves the exact text.' },
  { title: 'W1: the answer', wf: 'W1', press: 'Never ordered', say: 'The person who receives goods just answers out loud, in their language: “No, we never ordered this.” (Without the phone, tap Never ordered.)' },
  { title: 'W1: to the CA', wf: 'W1', press: 'Send to the CA (owner approves)', say: 'It never rejects by itself and never calls the supplier a fraud. One staff answer is not proof, so it goes to the accountant.' },
  { title: 'W1: the CA decides', wf: 'W1', press: 'Record: Keep Pending in IMS', say: 'The accountant can keep it Pending while they check. Pressing it records that on the simulated portal and finishes this case; on the real portal the accountant applies it themselves.' },
  { title: 'W2: ask the supplier', wf: 'W2', press: 'Approve as owner', say: 'A different client: here the shop has the bill, but the supplier never reported it. With the owner’s OK, the agent asks the supplier to fix it.' },
  { title: 'W2: a day passes', wf: 'W2', press: 'A day passes', say: 'The agent checks the portal every day. When the supplier files a correction, the case closes and says which month the credit lands in. That is a rule card, not the model.' },
  { title: 'W2: what differs', wf: 'diff', say: 'Here the supplier filed a smaller amount than the bill. The agent puts the two side by side and names only what differs. If a supplier stays silent after three checks, it goes to the CA.' },
  { title: 'W3: keep evidence', wf: 'W3', say: 'Another client: this supplier’s registration was cancelled back to a past date. The agent built an evidence pack: what we have, what is missing. It guarantees nothing; the accountant judges it.' },
  { title: 'Read-back', press: 'Prepare the read-back', say: 'Before anything is filed, the owner reads what is being prepared in their name, in their language. Every figure is computed, and the translation must carry the same numbers.' },
  { title: 'To the owner’s phone', press: 'Send to the owner’s phone (voice)', say: 'The owner can also hear it as a voice note on their phone.' },
  { title: 'The owner says yes', press: 'Record owner confirmation', say: 'It prepares; the owner approves every message; the accountant files. It never files and never touches money.' },
  { title: 'Close', say: 'The accountant pays a monthly fee; the trader uses it free. Then: our ask, from the deck.' },
];

// Curly apostrophes in the cue, straight ones on the buttons: compare without the difference.
const plain = (s) => s.replaceAll('’', "'").trim();

export default function DemoGuide({ step: savedStep, setStep, onClose, mode, fresh }) {
  const quick = mode === 'quick';
  const list = quick ? QUICK_STEPS : STEPS;
  const step = list[savedStep] ? savedStep : 0;
  const s = list[step];
  const [there, setThere] = useState(true);  // is the button to press on screen?
  // picked once per guide; kept for the tab, since opening another client's case remounts the workspace
  const [picks, setPicks] = useState(() => fresh ? null : JSON.parse(sessionStorage.getItem('guide-picks') || 'null'));

  useEffect(() => {
    if (!picks) Promise.all([getToday(), getMode()]).then(([t, m]) => { const p = pickCases(t, m.lang); sessionStorage.setItem('guide-picks', JSON.stringify(p)); setPicks(p); })
      .catch(() => setPicks({}));
  }, [picks]);

  useEffect(() => {
    const c = picks?.[s.wf];
    const here = caseFromHash();
    if (c && !(here?.client === c.client_id && here?.case === c.case_id)) window.location.hash = `${c.link}?guide=${mode}`;
  }, [step, picks, mode]); // eslint-disable-line react-hooks/exhaustive-deps

  // Point at the real button. The page re-renders as cases load and change, so keep re-pointing while the step lasts.
  useEffect(() => {
    let scrolled = false;
    const mark = () => {
      document.querySelectorAll('[data-guide]').forEach((el) => el.removeAttribute('data-guide'));
      if (!s.press) return;
      // labels too: "Add a bill photo" is a label wrapping a file input
      const el = [...document.querySelectorAll('button, label')].find((b) => plain(b.textContent) === plain(s.press));
      setThere(Boolean(el));
      if (!el) return;
      // a button on a case tab that isn't showing: open that tab first
      const panel = el.closest('[role="tabpanel"]');
      if (panel && !panel.offsetParent) document.getElementById(panel.getAttribute('aria-labelledby'))?.click();
      el.setAttribute('data-guide', '');
      if (!scrolled) { el.scrollIntoView({ block: 'center', behavior: 'smooth' }); scrolled = true; }
    };
    mark();
    const t = setInterval(mark, 400);
    return () => { clearInterval(t); document.querySelectorAll('[data-guide]').forEach((el) => el.removeAttribute('data-guide')); };
  }, [step, s.press]);

  useEffect(() => {
    const key = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, [onClose]);

  const btn = 'inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 text-sm font-semibold disabled:opacity-40';
  return (
    <section aria-label="Demo guide" className="sticky top-0 z-20 border-b border-accent-200 bg-accent-50 px-6 py-3 no-print">
      <div className="flex items-start gap-4">
        <div className="flex-1 min-w-0" aria-live="polite">
          <p className="text-xs font-bold uppercase tracking-wider text-accent-700">
            {quick ? 'See it in 3 minutes' : 'Demo guide'} · step {step + 1} of {list.length} · {s.title}
          </p>
          <p className="text-sm text-gray-900 mt-0.5">
            {!s.press ? (quick ? 'Read this. ' : 'Just talk. ') : <>Do this: press <span className="font-semibold">{s.press}</span>{there ? ' (highlighted). ' : '. It is not on screen yet: finish the step before it. '}</>}
            <span className="italic text-gray-700">{quick ? 'What you are seeing: ' : 'Say: '}{s.say}</span>
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <button type="button" className={`${btn} border-gray-300 bg-white text-gray-700`} disabled={step === 0}
                  onClick={() => setStep(step - 1)}><ChevronLeft className="w-4 h-4" />Back</button>
          <button type="button" className={`${btn} border-accent-600 bg-accent-600 text-white`} disabled={step === list.length - 1}
                  onClick={() => setStep(step + 1)}>Next<ChevronRight className="w-4 h-4" /></button>
          <button type="button" className={`${btn} border-gray-300 bg-white text-gray-700`} onClick={onClose}
                  aria-label="Close the demo guide"><X className="w-4 h-4" /></button>
        </div>
      </div>
    </section>
  );
}
