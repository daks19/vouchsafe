import React from 'react';
import { Check } from 'lucide-react';
import { STATUS, TURN } from '../../status';
import { nextStep } from './caseWords';

// The case's path in four steps, read from its history: what is done, where it waits, what is next.
// Labels only, no figures: every number stays in the server-checked texts.
function steps(d, K, closed) {
  const who = d.facts.to?.split(' (')[0] ?? 'the shop';
  if (d.workflow === 'W1') return [
    ['Found on the portal, no bill', true], [`Ask ${who}`, K.has('shop.asked')],
    [`${who} answers`, K.has('shop.replied') || K.has('bill.received')], ['Decision', closed]];
  if (d.workflow === 'W2') return [
    ['Supplier’s record is wrong', true], ['Ask the supplier', K.has('supplier.messaged')],
    ['Check the portal daily', closed || K.has('ca.handoff') || d.waiting?.action === 'ca_handoff'],
    ['Fixed, or the CA decides', closed]];
  if (d.workflow === 'W4') return [
    ['Credit note in IMS', true], ['Ask the owner what it is for', K.has('owner.messaged')],
    ['The owner answers', K.has('owner.replied')], ['The CA decides in IMS', closed]];
  return [
    ['Registration cancelled', true], ['Check the proof', K.has('portal.checked')],
    ['Send to the CA', K.has('ca.handoff')], ['CA decides', closed]];
}

export default function Journey({ detail: d }) {
  const K = new Set(d.timeline.map((e) => e.kind));
  const declined = d.status === 'declined';
  const closed = (K.has('case.closed') || d.status === 'resolved') && !declined;
  const list = steps(d, K, closed);
  const TurnIcon = TURN[nextStep(d).turn]?.icon;
  const current = declined || closed ? -1 : list.findIndex(([, done]) => !done);
  return (
    // one connected line, so the four read as one path
    <ol className="grid grid-cols-1 sm:grid-cols-4" aria-label="Where this case is">
      {list.map(([label, done], i) => {
        const now = i === current;
        const state = done ? 'Done' : now ? 'Now' : declined ? 'Stopped' : closed ? 'Not needed' : 'Next';
        return (
          <li key={label} aria-current={now ? 'step' : undefined}
              className={`border-l-4 py-1.5 pl-3 transition-colors duration-500 sm:border-l-0 sm:border-t-4 sm:py-0 sm:pl-0 sm:pr-3 sm:pt-2 ${done ? 'border-emerald-600' : now ? 'border-accent-600' : 'border-gray-200'}`}>
            <span className={`flex items-center gap-1 text-xs font-bold ${done ? 'text-emerald-800' : now ? 'text-accent-700' : 'text-gray-600'}`}>
              {done ? <Check className="h-3 w-3" aria-hidden="true" /> : now && TurnIcon ? <TurnIcon className="h-3 w-3" aria-hidden="true" /> : <span aria-hidden="true">{i + 1}.</span>}{state}
            </span>
            <span className={`mt-0.5 block text-xs leading-snug ${done || now ? 'font-semibold text-gray-900' : 'text-gray-700'}`}>{label}</span>
          </li>
        );
      })}
    </ol>
  );
}
