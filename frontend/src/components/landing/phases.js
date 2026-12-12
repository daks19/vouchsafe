// The landing film's five phases: for each, the problem, the fix and who acts, written for each kind of case
// (W1 on the portal with no bill, W2 not on GSTR-2B, W3 registration cancelled). A plain string is the same for all three.

export const PHASES = [
  { id: 'find', title: 'Find the gap',
    problem: { W1: 'The portal shows a purchase your books do not.', W2: 'The GST on a bill you paid is stuck.',
               W3: "A supplier's registration was cancelled." },
    fix: 'Vouchsafe reads every bill and checks it against what the GST portal holds.',
    who: 'Software' },
  { id: 'ask', title: 'Ask the right person',
    problem: { W1: 'Someone has to ask the shop, in words they will read.', W2: 'Someone has to ask the supplier, in words they will read.',
               W3: 'There is no one to ask.' },
    fix: { W1: "It drafts the question in that person's language, and checks every figure against the case.",
           W2: "It drafts the question in that person's language, and checks every figure against the case.",
           W3: 'It writes a note for the CA, and checks every figure against the case.' },
    who: 'Software' },
  { id: 'approve', title: 'A person approves',
    problem: 'Nothing should go out without a person.',
    fix: { W1: 'A person approves the exact words. Change one letter and the approval no longer counts.',
           W2: 'A person approves the exact words. Change one letter and the approval no longer counts.',
           W3: 'A person approves the note the same way. Change one letter and the approval no longer counts.' },
    who: 'You' },
  { id: 'answer', title: 'The answer',
    problem: { W1: 'Answers come slowly, to a CA with many clients.', W2: 'Answers come slowly, to a CA with many clients.',
               W3: 'The evidence is scattered across papers and portals.' },
    fix: { W1: "The shop's answer lands on the case, and the CA decides.",
           W2: 'Vouchsafe checks the portal every day until the bill shows.',
           W3: 'The evidence is gathered on the case, and the CA decides.' },
    who: { W1: 'The shop, then the CA', W2: 'The supplier', W3: 'The CA' } },
  { id: 'file', title: 'Prepare and file',
    problem: 'Return day is when mistakes cost money.',
    fix: 'The GSTR-3B figures come from code, ready to check. A person files.',
    who: 'You' },
];

export const line = (phase, field, kind) => (typeof phase[field] === 'string' ? phase[field] : phase[field][kind]);
