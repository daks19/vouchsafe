// "See it in 3 minutes": the guide's second list. Same shape as STEPS (DemoGuide.jsx); `say` is what the visitor is looking at.
// Every `press` is the label of a real button. The visitor presses it: an approval is always a person's.
export const QUICK_STEPS = [
  { title: 'A bill nobody confirmed', wf: 'W1', say: 'This bill is on the GST portal but not in the shop’s books. Vouchsafe asks the shop, in the shop’s own language, before anything reaches the accountant.' },
  { id: 'safeguards', title: 'A wrong amount is blocked', wf: 'W1', press: 'AI changes a number', say: 'A faulty AI changes one amount in the draft. The number guard stops it: no figure the case did not compute can go out.' },
  { title: 'The question, in the shop’s language', wf: 'W1', press: 'Approve as owner', say: 'The owner approves the exact text. If one word changes after it was shown, the approval no longer counts.' },
  { title: 'The answer', wf: 'W1', press: 'Never ordered', say: 'The person who receives goods says it was never ordered. With live AI you can type your own reply in any language instead: the history shows which AI read it.' },
  { title: 'To the CA, never an automatic reject', wf: 'W1', press: 'Send to the CA (owner approves)', say: 'One staff answer is not proof, so the agent never rejects the bill by itself. It hands over the case with the evidence.' },
  { title: 'The CA decides', wf: 'W1', press: 'Record: Keep Pending in IMS', say: 'The accountant keeps the bill Pending while they check. The portal here is simulated; the agent never files and never moves money.' },
  { title: 'Check the record', say: 'Open Audit trail in the menu. Press “Change one rupee in a copy and check it”: the chain stops agreeing at the exact event.' },
];
