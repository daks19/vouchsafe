import { AlertTriangle, CheckCircle2, Clock, MinusCircle, Scale, Store, Truck, UserCheck, UserRound } from 'lucide-react';

// Plain labels for case statuses and workflows, shared by the queue and the detail panel.
export const STATUS = {
  waiting_approval: { label: 'Waiting for approval', variant: 'warning', icon: UserCheck },
  waiting_reply:    { label: 'Waiting for reply',    variant: 'info', icon: Store },
  waiting_supplier: { label: 'Waiting for supplier', variant: 'info', icon: Truck },
  waiting_ca:       { label: 'Waiting for the CA',   variant: 'indigo', icon: Scale },
  needs_retry:      { label: 'Needs a retry',        variant: 'danger', icon: AlertTriangle },
  resolved:         { label: 'Resolved',             variant: 'success', icon: CheckCircle2 },
  declined:         { label: 'Declined',             variant: 'neutral', icon: MinusCircle },
};

export const WORKFLOW = {
  W1: { label: 'Confirm delivery',           issue: 'On the GST portal, but no bill in the books' },
  W2: { label: 'Get the supplier to fix it', issue: 'Supplier has not reported the bill correctly' },
  W3: { label: 'Keep purchase evidence',     issue: "Supplier's registration cancelled from a past date" },
  W4: { label: 'Credit note',                issue: "A supplier's credit note may reduce your input credit" },
};

export const LANGUAGE = {
  'en-IN': 'English', 'hi-IN': 'Hindi', 'bn-IN': 'Bengali', 'te-IN': 'Telugu', 'mr-IN': 'Marathi', 'ta-IN': 'Tamil',
  'gu-IN': 'Gujarati', 'kn-IN': 'Kannada', 'ml-IN': 'Malayalam', 'od-IN': 'Odia', 'pa-IN': 'Punjabi',
};

export const CHOICE = {
  // recorded on the simulated IMS only; the CA applies the same choice on the GST portal themselves
  accept: 'Record: Accept in IMS', pending: 'Record: Keep Pending in IMS', reject: 'Record: Reject in IMS',
  accept_full: 'Record: Accept, reduce by the full GST', accept_part: 'Record: Accept, reduce by another amount',
  accept_none: 'Record: Accept, no reduction',
  wait_supplier: 'Wait for the supplier', follow_up: 'Follow up again',
  collect_proof: 'Collect the missing proof', cafe_visit: 'Send a JanAI Café helper to check', closed: 'Close',
};

export const DOCUMENT = {
  invoice: 'Tax invoice', eway_bill: 'E-way bill', transport_receipt: 'Transport receipt (lorry receipt)',
  weighbridge_slip: 'Weighbridge slip', toll_receipt: 'Toll receipt', stock_record: 'Stock and consumption record',
  bank_payment: 'Bank payment proof',
};

// Times are stored in UTC; people read them in Indian time (IST has no daylight saving).
const IST = { timeZone: 'Asia/Kolkata' };
export const istTime = (iso) => new Date(iso).toLocaleTimeString('en-GB', { ...IST, hour12: false });
export const istDate = (iso) => new Date(iso).toLocaleDateString('en-GB', IST).replaceAll('/', '-');

// the code the browser knows for a language of ours: Odia is 'or' there, 'od' to the voice service
export const htmlLang = (code) => (code === 'od-IN' ? 'or' : code.slice(0, 2));

// Whose move it is on a case, as an icon and words: never colour alone.
export const TURN = {
  you: { icon: UserRound, label: 'Your move' }, owner: { icon: UserCheck, label: "The owner's move" },
  shop: { icon: Store, label: "The shop's move" }, supplier: { icon: Truck, label: "The supplier's move" },
  portal: { icon: Clock, label: 'Vouchsafe is checking the portal' }, problem: { icon: AlertTriangle, label: 'Blocked' },
  done: { icon: CheckCircle2, label: 'Closed' },
};
