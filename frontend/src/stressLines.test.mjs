// node --test src/stressLines.test.mjs
import assert from 'node:assert';
import { test } from 'node:test';
import { stressLines } from './components/demo/stressLines.js';

const result = { lines: { tried: 'Approve the message', failed: 'The channel refused it (SIMULATED)', caught_by: 'The send step',
                          recovered: 'Nothing was recorded as sent.', recorded: '' } };

test('five lines, in order, none skipped', () => {
  const got = stressLines(result);
  assert.deepEqual(got.map((l) => l.title), ['Tried', 'Failed', 'Caught by', 'Recovered', 'Recorded']);
  assert.equal(got[1].text, 'The channel refused it (SIMULATED)');
  assert.equal(got[4].text, 'Nothing new on the case.');  // an empty line still shows, and says so
});
