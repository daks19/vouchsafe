// A copy of the exported audit trail with one rupee figure changed by 1, so a visitor can watch the check fail.
const FIGURE = /₹([\d,]+)(\.\d+)?/;

export function tamperedCopy(copy) {
  const events = copy.events.map((e) => ({ ...e }));
  const index = Math.max(0, events.findIndex((e) => FIGURE.test(e.summary ?? '')));
  const e = events[index];
  const m = FIGURE.exec(e.summary ?? '');
  if (!m) {
    e.summary = `${e.summary ?? ''}.`;  // shortcut: only a text edit when no figure exists, any change breaks the chain
    return { copy: { ...copy, events }, index, from: '', to: '' };
  }
  const to = `₹${(Number(m[1].replace(/,/g, '')) + 1).toLocaleString('en-IN')}${m[2] ?? ''}`;
  e.summary = e.summary.replace(m[0], to);
  return { copy: { ...copy, events }, index, from: m[0], to };
}
