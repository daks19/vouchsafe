// What the landing's case desk shows and whether it is playing. Plain functions, so the rules are tested without a browser.
export const STEP_MS = 4500;
export const STEP_IDS = ['find', 'ask', 'approve', 'answer', 'file'];

// `held`: the visitor clicked a step or pressed pause (or asked for less motion): it stays until they press play
export const initial = (reduced) => ({ step: 0, held: reduced, hover: false, focus: false, hidden: false });
export const playing = (s) => !s.held && !s.hover && !s.focus && !s.hidden;

export function desk(s, e) {
  switch (e.type) {
    case 'tick': return playing(s) ? { ...s, step: (s.step + 1) % STEP_IDS.length } : s;
    case 'go': return { ...s, step: e.step, held: true };
    case 'toggle': return { ...s, held: !s.held };
    case 'hover': return { ...s, hover: e.on };
    case 'focus': return { ...s, focus: e.on };
    case 'hidden': return { ...s, hidden: e.on };
    case 'case': return { ...s, step: 0 };
    default: return s;
  }
}
