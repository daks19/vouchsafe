// The four questions Ask offers before the first one, led by what the page on screen is about.
const SERVER = ['How much GST is in question?', 'How much can we claim this month?', 'What needs me now?',
  'Which bills are missing in GSTR-2B?', 'When is the next return due?'];
const LEAD = {
  reconcile: 'Which bills are missing in GSTR-2B?', missing: 'Which bills are missing in GSTR-2B?',
  'return-pack': 'How much can we claim this month?', deadlines: 'When is the next return due?',
};

export function suggestFor(path, caseTitle) {
  const lead = caseTitle ? `What is happening with ${caseTitle}?` : LEAD[path];
  return [lead, ...SERVER].filter((q, i, all) => q && all.indexOf(q) === i).slice(0, 4);
}
