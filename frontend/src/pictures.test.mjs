import assert from 'node:assert';
import { flowLines, widths, plainLine, stripPoints, getLook, setLook, LOOK_KEY } from './components/pictures/model.js';

const itc = [
  { kind: 'ready', line: 'Ready to claim', why: 'w', bills: 10, gst: '27787.50' },
  { kind: 'cancelled', line: 'Held back: registration cancelled', why: 'w', bills: 2, gst: '11232.00' },
  { kind: 'later', line: 'Comes in a later month', why: 'w', bills: 0, gst: '0' },
  { kind: 'duplicates', line: 'Duplicate entry', why: 'w', bills: 1, gst: null },
];
assert.deepEqual(flowLines(itc).map((l) => [l.kind, l.tone]), [['ready', 'success'], ['cancelled', 'danger']]);
assert.deepEqual(flowLines([]), []);

assert.deepEqual(widths(['30', '10']), [75, 25]);
assert.deepEqual(widths(['27787.50']), [100]);
assert.deepEqual(widths(['0', null]), [0, 0]);
assert.ok(widths(['0.10', '0.20']).every(Number.isFinite));

assert.equal(plainLine({ code: '4(A)(5)', label: 'All other ITC', total: '100.00', source: 's' }).meaning, "Credit you can claim on this month's bills");
assert.equal(plainLine({ code: '4(A)(5)', label: 'x', total: '100.00' }).filled, true);
assert.equal(plainLine({ code: '4(A)(1)', label: 'x', total: null }).filled, false);
assert.deepEqual(plainLine({ code: '5(1)', label: 'Exempt supplies', total: null, source: 'No data in Vouchsafe' }),
  { code: '5(1)', meaning: 'Exempt supplies', filled: false, ifEmpty: 'No data in Vouchsafe' });

const rows = [{ date: '2026-12-20', days_left: 31, label: 'b' }, { date: '2026-11-20', days_left: 1, label: 'a' },
  { date: '2026-11-01', days_left: -18, label: 'past' }, { date: '2027-01-20', days_left: 62, label: 'far' }];
assert.deepEqual(stripPoints(rows).map((p) => p.label), ['a', 'b']);
assert.equal(stripPoints(rows)[0].at, 1 / 45);
assert.deepEqual(stripPoints([{ date: 'x', days_left: 90, label: 'far' }]), []);

const store = (v) => ({ v, getItem() { return this.v; }, setItem(k, x) { this.v = x; } });
assert.equal(getLook(store(null)), 'plain');
assert.equal(getLook(store('charts')), 'charts');
assert.equal(getLook(store('weird')), 'plain');
assert.equal(getLook({ getItem() { throw new Error('private'); } }), 'plain');
const s = store(null); setLook('charts', s); assert.equal(s.v, 'charts');
assert.doesNotThrow(() => setLook('charts', { setItem() { throw new Error('private'); } }));
assert.equal(LOOK_KEY, 'vs-look');
console.log('pictures ok');
