// node src/route.test.mjs
import assert from 'node:assert';
import { routeFor } from './route.js';

assert.equal(routeFor('', false), null);
assert.equal(routeFor('', true), 'cases');
assert.equal(routeFor('#demo', false), 'cases');
assert.equal(routeFor('#case/0/W2%3AB029', false), 'cases');
assert.equal(routeFor('#today', false), 'today');
assert.equal(routeFor('#bill/IMG001', true), 'bills');
assert.equal(routeFor('#supplier/Bharath%20Electricals', false), 'suppliers');
console.log('route ok');
