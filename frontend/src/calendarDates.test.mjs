import test from 'node:test';
import assert from 'node:assert/strict';
import { merge } from './components/shell/calendarDates.js';

test('the client\'s own dates, then the other clients sharing a GSTR-3B date, in date order', () => {
  const mine = { client: 'Ganga', rows: [{ form: 'GSTR-3B', period: '10-2026', due: '2026-11-20', days_left: 1 }, { form: 'GSTR-1 / IFF', period: '10-2026', due: '2026-11-11', days_left: -8 }] };
  const practice = [{ date: '2026-11-20', days_left: 1, clients: ['Ganga', 'Kaveri', 'Godavari'] }, { date: '2026-11-22', days_left: 3, clients: ['Ganga'] }];
  const out = merge(mine, practice);
  assert.deepEqual(out.map((r) => [r.date, r.what, r.who]), [
    ['2026-11-11', 'GSTR-1 / IFF for 10-2026', 'Ganga'],
    ['2026-11-20', 'GSTR-3B', '2 other clients'],
    ['2026-11-20', 'GSTR-3B for 10-2026', 'Ganga'],
  ]);
});

test('no client on screen: only the practice dates', () => {
  assert.equal(merge(null, [{ date: '2026-11-20', days_left: 1, clients: ['A'] }])[0].who, 'A');
});
