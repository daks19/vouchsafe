import assert from 'node:assert';
import { PHASES, line } from './components/landing/phases.js';

assert.deepEqual(PHASES.map((p) => p.id), ['find', 'ask', 'approve', 'answer', 'file']);
for (const p of PHASES) for (const field of ['problem', 'fix', 'who']) for (const kind of ['W1', 'W2', 'W3']) {
  const s = line(p, field, kind);
  assert.ok(typeof s === 'string' && s.trim().length > 1, `${p.id} ${field} ${kind}`);
}
