// node src/route.test.mjs
import assert from 'node:assert';
import { routeFor, safeDecode, splitHash, tabFor } from './route.js';

assert.equal(routeFor('', false), null);
assert.equal(routeFor('', true), 'cases');
assert.equal(routeFor('#demo', false), 'cases');
assert.equal(routeFor('#case/0/W2%3AB029', false), 'cases');
assert.equal(routeFor('#today', false), 'today');
assert.equal(routeFor('#bill/IMG001', true), 'bills');
assert.equal(routeFor('#supplier/Bharath%20Electricals', false), 'suppliers');
assert.equal(routeFor('#today?show=shop', false), 'today');
assert.equal(routeFor('#cases?show=bogus', false), 'cases');
assert.equal(tabFor('#cases?show=you'), 'cases');
assert.equal(tabFor('#case/0/'), 'cases');
assert.equal(splitHash('#portfolio?priority=overdue').params.get('priority'), 'overdue');
assert.equal(safeDecode('100%'), null);
assert.equal(safeDecode('Bharath%20Electricals'), 'Bharath Electricals');
console.log('route ok');
