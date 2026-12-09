// node src/guide.test.mjs
import assert from 'node:assert';
import { pickCases } from './guide.js';

const row = (client_id, case_id, status, reason = '') => ({ client_id, case_id, workflow: case_id.slice(0, 2), status, reason, link: `#case/${client_id}/${encodeURIComponent(case_id)}` });
const today = {
  needs_you: [
    row(13, 'W1:A|X/1', 'waiting_approval'),
    row(13, 'W2:B1', 'waiting_approval', 'not reported'),
    row(5, 'W1:B|Y/2', 'waiting_approval'),
    row(2, 'W2:B8', 'waiting_approval', 'not reported'),
    row(9, 'W3:C', 'waiting_ca'),
    row(1, 'W3:D', 'waiting_approval'),
  ],
  waiting: [row(2, 'W2:B10', 'waiting_supplier', 'the supplier reported a different amount.')],
};
const p = pickCases(today);
assert.equal(p.W1.case_id, 'W1:A|X/1');
assert.equal(p.W2.case_id, 'W2:B8');            // a client the guide hasn't shown yet
assert.equal(p.diff.case_id, 'W2:B10');         // the case where the amounts differ
assert.equal(p.W3.case_id, 'W3:C');             // a different client again
assert.equal(new Set([p.W1, p.W2, p.W3].map((x) => x.client_id)).size, 3);
assert.deepEqual(pickCases({ needs_you: [], waiting: [] }), {});  // nothing to show: steps just talk
// W1 goes to the phone-holder: a client served in the stage's language comes first, else the first W1
const two = { needs_you: [{ ...row(4, 'W1:D|Y/1', 'waiting_approval'), language: 'hi-IN' }, { ...row(5, 'W1:E|Z/1', 'waiting_approval'), language: 'ta-IN' }], waiting: [] };
assert.equal(pickCases(two, 'ta-IN').W1.case_id, 'W1:E|Z/1');
assert.equal(pickCases(two, 'bn-IN').W1.case_id, 'W1:D|Y/1');
