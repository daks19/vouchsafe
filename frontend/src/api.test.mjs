// node src/api.test.mjs
import assert from 'node:assert';
import { call, clientPageHref, route, setWorkspace, whenSignedOut } from './api.js';

let told = 0;
whenSignedOut(() => { told += 1; });
const answer = (status) => { globalThis.fetch = async () => ({ ok: status < 400, status, json: async () => ({ detail: 'Please sign in.' }) }); };

answer(401);
await assert.rejects(call('/api/suppliers'), { status: 401 });
assert.equal(told, 1, 'a data page signed out: the app is told');
await assert.rejects(call('/api/me'), { status: 401 });
assert.equal(told, 1, 'checking who is signed in is not a dropped session');
answer(500);
await assert.rejects(call('/api/reconcile'), { status: 500 });
assert.equal(told, 1, 'other errors stay on the page');

setWorkspace(42);
assert.equal(clientPageHref('reconcile', { row: 'BE/6074', case: 'W2:B030' }), '#reconcile?client=42&row=BE%2F6074&case=W2%3AB030');
assert.equal(clientPageHref('return-pack', { client: 5, line: 'ready' }), '#return-pack?client=5&line=ready');
setWorkspace(null);
assert.equal(clientPageHref('bills'), '#bills');
console.log('api ok');

assert.equal(route('/api/tally.xml'), '/api/tally.xml');
setWorkspace(7);
assert.equal(route('/api/tally'), '/api/w/7/tally');
assert.equal(route('/api/tally.xml'), '/api/w/7/tally.xml');
setWorkspace(null);
