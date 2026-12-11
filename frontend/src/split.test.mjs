import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// App.jsx hands its work screens to Workspace.jsx (a separate download). Whatever moved must take its parts with it:
// the build passes, then the page goes blank.
test('every component App and Workspace draw is imported or defined in the same file', () => {
  const lost = [];
  for (const file of ['src/App.jsx', 'src/Workspace.jsx', 'src/components/shell/AccountBar.jsx']) {
    const code = readFileSync(file, 'utf8');
    const known = new Set([
      ...[...code.matchAll(/\bimport\s+(\w+)/g)].map((m) => m[1]),
      ...[...code.matchAll(/import\s+(?:\w+\s*,\s*)?\{([^}]*)\}/g)].flatMap((m) => m[1].split(',').map((x) => x.split(' as ').pop().trim())),
      ...[...code.matchAll(/\b(?:function|const|let|class)\s+([A-Z]\w*)/g)].map((m) => m[1]),
    ]);
    for (const tag of new Set([...code.matchAll(/<([A-Z]\w*)/g)].map((m) => m[1]))) if (!known.has(tag)) lost.push(`${file}: <${tag}>`);
  }
  assert.deepEqual(lost, []);
});
