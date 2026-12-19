// Plain words for a case: the amount, who acts next, and one line per history event.
// Figures are only formatted here, never computed: they come from the case's own facts.
import { CHOICE } from '../../status';

// Intl takes the server's decimal string as an exact decimal (no float rounding on the way).
const INR = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 2 });
export const rupees = (s) => (s == null || s === '' ? null : INR.format(s));
export const dmy = (iso) => iso?.split('-').reverse().join('-');

// "Manju (receives goods at the shop)" -> "Manju"; "Bharath Electricals (+91 90000 00010)" -> "Bharath Electricals"
export const nameOf = (to) => (to ?? '').replace(/\s*\(.*$/, '') || null;

export const READ_AS = { arrived: 'arrived', still_coming: 'still coming', never_ordered: 'never ordered', partly_arrived: 'only part came',
                         returned: 'sent back', other_branch: 'another branch', discount: 'a discount',
                         not_known: "doesn't know", unclear: 'unclear' };

// The plain issue: W2 says which problem the supplier's record has.
export function issueOf(d) {
  if (d.workflow === 'W1') return 'On the GST portal, but the shop has no bill for it';
  if (d.workflow === 'W3') return "The supplier's registration was cancelled from a past date";
  if (d.workflow === 'W4') return 'A supplier sent a credit note: it may reduce your input credit';
  return d.facts.problem === 'amount_mismatch' ? 'The supplier reported a different amount from the bill'
    : 'The supplier has not reported this bill on the GST portal';
}

// Supplier, invoice and amount, as figures the case already holds.
export function amountOf(f) {
  if (f.value) return `${rupees(f.value)} invoice value`;
  if (f.taxable) {
    const risk = f.at_risk && f.at_risk !== f.tax ? ` · ${rupees(f.at_risk)} GST at risk` : '';
    return `Taxable ${rupees(f.taxable)} · GST ${rupees(f.tax)}${risk}`;
  }
  if (f.effective_from) return `Registration cancelled from ${dmy(f.effective_from)}`;
  return null;
}

// Who moves next. tone: you (the CA or owner on this page), others, problem, done.
export function nextStep(d) {
  const w = d.waiting;
  if (d.status === 'needs_retry') return { who: 'A step failed', why: 'Nothing was sent. Try the step again.', tone: 'problem', turn: 'problem', blocked: 'Nothing was sent. Try the step again.' };
  // an assistant or a shop owner reads: the button that would be refused is not offered
  if (d.can_approve === false && (w?.type === 'approval' || w?.type === 'ca_decision')) {
    return { who: 'Waiting for the CA', why: w.type === 'approval' ? 'Only the CA approves what goes out. You can read the exact text below.' : 'Only the CA records the IMS decision.', tone: 'others', turn: 'owner' };
  }
  if (w?.type === 'approval') {
    if (w.approver === 'CA') return { who: 'Your decision', why: 'Read the text below, then approve or decline it.', tone: 'you', turn: 'you' };
    if (w.action === 'ims_pending') return { who: 'Approve keeping this invoice Pending in IMS', why: 'Approval records Pending on the simulated portal while the goods are on their way.', tone: 'you', turn: 'owner' };
    // the task, said once where it is done: what is approved and for whom
    return { who: w.action === 'ca_handoff' ? 'Approve handing this to the CA' : d.workflow === 'W1' ? 'Approve question to the shop' : d.workflow === 'W4' ? 'Approve question to the owner' : 'Approve supplier message', turn: 'owner',
             why: w.action === 'ca_handoff' ? 'The owner approves handing this case to you.'
               : `The owner approves this exact message to ${nameOf(w.to)} before it is sent.`, tone: 'you' };
  }
  if (w?.type === 'ca_decision') return { who: 'Your decision', why: 'Record your IMS decision. Vouchsafe saves it on the simulated portal only; you apply it on the GST portal yourself.', tone: 'you', turn: 'you' };
  if (w?.type === 'reply') return { who: `Waiting for ${nameOf(w.from)}'s reply`, why: 'Nothing for you to do until they answer.', tone: 'others', turn: { W1: 'shop', W4: 'owner' }[d.workflow] ?? 'supplier' };
  if (w?.type === 'event') return { who: 'Waiting for the supplier to file', why: `Portal checks so far: ${w.checks_done}.`, tone: 'others', turn: 'portal' };
  return { who: d.status === 'declined' ? 'Closed: declined' : 'Closed', why: d.outcome, tone: 'done', turn: 'done' };
}

const PORTAL = { matched: 'the bill now matches', amount_mismatch: 'the amounts still differ', missing_in_2b: 'still not reported' };

// One history event as a short sentence; null for events that only repeat the next one.
export function historyLine(e, f = {}) {
  const s = e.summary ?? '';
  const [who, verb] = e.kind.split('.');
  const what = (x) => (x.startsWith('ca_handoff') ? 'handing the case to the CA' : 'the message');
  switch (e.kind) {
    case 'case.open': return 'Case opened';
    case 'owner.approved': case 'CA.approved': case 'owner.declined': case 'CA.declined':
      return `${who === 'CA' ? 'CA' : 'Owner'} ${verb} ${what(s)}`;
    case 'shop.asked': case 'supplier.messaged':
      return s.replace(/\s*\([^)]*\)(?= in )/, '').replace(/^Sent to/, e.kind === 'shop.asked' ? 'Question sent to' : 'Message sent to');
    case 'shop.replied': return `${nameOf(f.receiver ?? f.to) ?? 'The shop'} replied: “${s}”`;
    case 'reply.read_by': return s;
    case 'reply.understood': return `Read as: ${READ_AS[s] ?? s}`;
    case 'ca.handoff': return 'Handed to the CA';
    case 'ca.decided': return `CA chose: ${(CHOICE[s.split(/[:;( ]/)[0]] ?? s).replace(/^Record: /, '')}`;
    case 'ca.decision_refused': return `Decision not saved: ${s}`;
    case 'ims.ca_saved': case 'ims.pending_saved': return `Saved in IMS: ${s} (simulated portal)`;
    case 'ims.save_failed': return `The portal refused the IMS save: ${s}`;
    case 'event.received': return s === 'day_passed' ? 'A day passed (demo)' : null;
    case 'portal.checked': {
      const m = /^check (\d+): (.*)$/.exec(s);
      if (!m) return `Portal checked: ${s.replace(/(\d{4})-(\d\d)-(\d\d)/, '$3-$2-$1').replace('bills exposed', 'bills affected')}`;
      return `Portal check ${m[1]}: ${PORTAL[m[2]] ?? m[2]}`;
    }
    case 'case.closed': return s === 'declined' ? 'Closed: nothing was sent' : 'Closed';
    default: return s;
  }
}

// Who or what caused each line of a case's history, so a shop's reply, a bill photo and the CA's decision never
// look alike: [label, colours]. The AI only reads a reply; the reading is labelled as such, never as the shop.
const SOURCE = {
  'shop.replied': ['Shop replied', 'bg-amber-100 text-amber-900'], 'supplier.replied': ['Supplier replied', 'bg-amber-100 text-amber-900'],
  'reply.understood': ['Reading of the reply', 'bg-violet-100 text-violet-900'], 'reply.read_by': ['Reading', 'bg-violet-100 text-violet-900'], 'bill.received': ['Bill photo', 'bg-emerald-100 text-emerald-900'],
  'shop.asked': ['Message sent', 'bg-sky-100 text-sky-900'], 'supplier.messaged': ['Message sent', 'bg-sky-100 text-sky-900'],
  'event.received': ['Demo', 'bg-gray-100 text-gray-700'],
};
const BY_WHO = { owner: ['Owner', 'bg-indigo-100 text-indigo-900'], CA: ['CA', 'bg-accent-100 text-accent-900'], ca: ['CA', 'bg-accent-100 text-accent-900'],
  ims: ['Portal (simulated)', 'bg-cyan-100 text-cyan-900'], portal: ['Portal (simulated)', 'bg-cyan-100 text-cyan-900'] };
export const sourceOf = (e) => SOURCE[e.kind] ?? (e.kind === 'ca.handoff' ? ['Vouchsafe', 'bg-gray-100 text-gray-700']
  : BY_WHO[e.kind.split('.')[0]] ?? ['Vouchsafe', 'bg-gray-100 text-gray-700']);

// One primary button per case; everything else outlined. Both are at least 40px tall (WCAG 2.5.8 asks 24).
export const BTN = {
  primary: 'inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-accent-600 px-4 py-2 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-50',
  secondary: 'inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-gray-400 bg-white px-4 py-2 text-sm font-semibold text-gray-800 hover:bg-gray-50 disabled:opacity-50',
};

// "in 1 day", "4 days ago": the one place that says how far a date is
export const daysAway = (n) => (n === 0 ? 'today' : n > 0 ? `${n} day${n === 1 ? '' : 's'} left` : `${-n} day${n === -1 ? '' : 's'} ago`);
