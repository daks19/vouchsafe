// node --test src/
import assert from 'node:assert';
import { test } from 'node:test';
import { tamperedCopy } from './tamper.js';

const copy = () => ({ fingerprint: 'f', events: [
  { kind: 'case.open', summary: 'Case opened' },
  { kind: 'ca.handoff', summary: 'Held back ₹1,000 until the supplier files' },
  { kind: 'ca.decided', summary: 'Kept ₹2,500 Pending' }] });

test('changes the first rupee figure by one rupee and says where', () => {
  const orig = copy();
  const { copy: c, index, from, to } = tamperedCopy(orig);
  assert.equal(index, 1);
  assert.equal(c.events[1].summary, 'Held back ₹1,001 until the supplier files');
  assert.equal([from, to].join('>'), '₹1,000>₹1,001');
  assert.equal(orig.events[1].summary, 'Held back ₹1,000 until the supplier files', 'the original is untouched');
});

test('with no rupee figure anywhere, changes one character of the first event', () => {
  const { copy: c, index } = tamperedCopy({ fingerprint: 'f', events: [{ kind: 'case.open', summary: 'Case opened' }] });
  assert.equal(index, 0);
  assert.notEqual(c.events[0].summary, 'Case opened');
});
