// node --test src/
import assert from 'node:assert';
import { suggestFor } from './askSuggest.js';

assert.equal(suggestFor('missing', null)[0], 'Which bills are missing in GSTR-2B?');
assert.equal(suggestFor('return-pack', null)[0], 'How much can we claim this month?');
assert.ok(suggestFor('cases', 'Tumkur Steel Works TSW/1489')[0].includes('TSW/1489'));
assert.equal(suggestFor('today', null).length, 4);
assert.equal(new Set(suggestFor('missing', null)).size, 4);
