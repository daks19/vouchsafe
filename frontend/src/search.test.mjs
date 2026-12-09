// node --test src/
import assert from 'node:assert';
import { ALIASES } from './aliases.js';
import { rank } from './search.js';

const E = [['today', 'Today', 'Work'], ['reconcile', 'Reconciliation', 'Client'], ['missing', 'Still missing', 'Client'],
  ['return-pack', 'Return pack', 'Client'], ['deadlines', 'Deadlines', 'Client']].map(([id, label, group]) =>
  ({ id, label, href: `#${id}`, group, kind: 'page', words: ALIASES[id] ?? [], suggest: id === 'today' }));
const cp = { id: 'c1', label: 'Chamundi Packaging CP/7781', href: '#case/0/x', group: 'Cases', kind: 'case', words: ['CP/7781'] };

assert.deepEqual(rank(E, '2b', {}).slice(0, 2).map((e) => e.id).sort(), ['missing', 'reconcile']);
assert.equal(rank(E, 'itc', {})[0].id, 'return-pack');
assert.ok(rank(E, '3B', {}).slice(0, 2).some((e) => e.id === 'deadlines'));
assert.deepEqual(rank(E, '', {}).map((e) => e.id), ['today']);
assert.equal(rank([...E, cp], 'cp/77', {})[0].id, 'c1');
assert.equal(rank(E, 'zzz', {}).length, 0);
assert.equal(rank(E, 'miss', { group: 'Work' })[0].id, 'missing');
assert.equal(rank(E, 'return', { group: 'Client' })[0].id, 'return-pack');
