import assert from 'node:assert';
import { initial, desk, playing, STEP_MS, STEP_IDS } from './components/landing/deskPlayer.js';
import { PHASES } from './components/landing/phases.js';

assert.equal(STEP_MS, 4500);
assert.deepEqual(STEP_IDS, PHASES.map((p) => p.id));

// ticks walk the five steps and wrap
let s = initial(false);
assert.ok(playing(s));
const seen = [s.step];
for (let i = 0; i < 5; i++) { s = desk(s, { type: 'tick' }); seen.push(s.step); }
assert.deepEqual(seen, [0, 1, 2, 3, 4, 0]);

// nothing advances while hovered, focused, hidden or held
for (const e of [{ type: 'hover', on: true }, { type: 'focus', on: true }, { type: 'hidden', on: true }, { type: 'toggle' }]) {
  const t = desk(initial(false), e);
  assert.ok(!playing(t));
  assert.equal(desk(t, { type: 'tick' }).step, 0);
}

// a click holds the step: hovering in and out does not resume
let c = desk(initial(false), { type: 'go', step: 3 });
c = desk(desk(c, { type: 'hover', on: true }), { type: 'hover', on: false });
assert.equal(c.step, 3);
assert.ok(!playing(c));
assert.ok(playing(desk(c, { type: 'toggle' })));

// a new case goes back to step 1 and keeps a hold
const held = desk(desk(initial(false), { type: 'go', step: 4 }), { type: 'case' });
assert.equal(held.step, 0);
assert.ok(held.held);
assert.equal(desk(desk(initial(false), { type: 'tick' }), { type: 'case' }).held, false);

// reduced motion never auto-plays
assert.ok(!playing(initial(true)));
