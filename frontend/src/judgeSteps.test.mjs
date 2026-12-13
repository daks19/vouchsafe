// node --test src/
import assert from 'node:assert';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { JUDGE_STEPS } from './components/demo/judgeSteps.js';

test('every judge step has a title and words, and fits in about 30 words', () => {
  for (const s of JUDGE_STEPS) { assert.ok(s.title && s.say); assert.ok(s.say.split(/\s+/).length <= 34, s.title); }
});

test('every button a judge is told to press exists', () => {
  const stress = readFileSync(new URL('../../src/gstagent/stress.py', import.meta.url), 'utf8');
  const guide = readFileSync(new URL('./components/demo/DemoGuide.jsx', import.meta.url), 'utf8');  // JSX: read as text
  for (const s of JUDGE_STEPS.filter((x) => x.press)) {
    assert.ok(guide.includes(`press: '${s.press}'`) || stress.includes(`Fault("${s.press}"`), s.press);
  }
});
