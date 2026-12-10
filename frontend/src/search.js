// Ctrl K ranking. entry = { id, label, href, group, kind: 'page' | 'case' | 'shortcut', words: [], suggest?: bool }.
const score = (text, q) => {
  const t = text.toLowerCase();
  if (t === q) return 100;
  if (t.startsWith(q)) return 80;
  if (t.split(/[\s/-]+/).some((w) => w.startsWith(q))) return 60;
  return t.includes(q) ? 40 : 0;
};

// Empty query: the suggested entries. Otherwise: matches by best score, the current group first, ties in input order.
export function rank(entries, query, { group } = {}) {
  const q = query.trim().toLowerCase();
  if (!q) return entries.filter((e) => e.suggest);
  return entries
    .map((e, i) => ({ e, i, s: Math.max(score(e.label, q), ...e.words.filter(Boolean).map((w) => score(w, q))) }))
    .filter((x) => x.s > 0)
    .map((x) => ({ ...x, s: x.s + (x.e.group === group ? 10 : 0) }))
    .sort((a, b) => b.s - a.s || a.i - b.i)
    .map((x) => x.e);
}
