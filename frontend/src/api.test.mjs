// node src/api.test.mjs
import assert from 'node:assert';
import { call, whenSignedOut } from './api.js';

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
console.log('api ok');
