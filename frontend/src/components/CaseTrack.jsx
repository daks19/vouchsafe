import React from 'react';
import { istTime } from '../status';

// Signal: where the case is on its way, read from its own history so W1's second approval (the hand-off) still
// shows that the shop was asked. The current stage pulses while the case waits on someone else.
const STAGES = ['Drafted', 'Asked', 'With the CA', 'Done'];
const BY_STATUS = { waiting_approval: 0, needs_retry: 0, waiting_reply: 1, waiting_supplier: 1, waiting_ca: 2, resolved: 3, declined: 3 };
const BY_EVENT = { 'shop.asked': 1, 'supplier.messaged': 1, 'cafe.requested': 1, 'shop.replied': 1, 'reply.understood': 1, 'ca.handoff': 2, 'case.closed': 3 };

export function stageOf(status, timeline = []) {
  return Math.max(BY_STATUS[status] ?? 0, ...timeline.map((e) => BY_EVENT[e.kind] ?? 0));
}

export default function CaseTrack({ status, timeline }) {
  const at = stageOf(status, timeline);
  const live = status === 'waiting_reply' || status === 'waiting_supplier';
  const last = timeline.at(-1);
  return (
    <div className="no-print space-y-2">
      <ol className="relative grid grid-cols-4" aria-label={`Progress: ${STAGES[at]}`}>
        {/* the rail behind the dots, filled up to the current stage */}
        <span aria-hidden="true" className="absolute left-[12.5%] right-[12.5%] top-[7px] h-0.5 bg-line" />
        <span aria-hidden="true" className="track-fill absolute left-[12.5%] top-[7px] h-0.5 bg-accent-600"
              style={{ width: `${(at / (STAGES.length - 1)) * 75}%` }} />
        {STAGES.map((name, i) => (
          <li key={name} className="relative flex flex-col items-center gap-1.5 text-center" aria-current={i === at ? 'step' : undefined}>
            <span aria-hidden="true" className={`h-4 w-4 rounded-full border-2 ${i < at ? 'border-accent-600 bg-accent-600'
              : i === at ? `${at === 3 ? 'border-emerald-600 bg-emerald-600' : 'border-accent-600 bg-panel'} ${i === at && live ? 'signal-live' : ''}`
              : 'border-line-strong bg-panel'}`} />
            <span className={`text-xs ${i === at ? 'font-semibold text-ink' : 'text-ink-muted'}`}>{name}</span>
          </li>
        ))}
      </ol>
      {last && (
        <p key={timeline.length} className="tick-in flex gap-2 text-xs text-ink-muted" aria-live="polite">
          <time className="font-mono shrink-0" dateTime={last.at} title="Indian time (IST)">{istTime(last.at)}</time>
          <span className="line-clamp-1">Latest: {last.summary}</span>
        </p>
      )}
    </div>
  );
}
