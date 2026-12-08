// Which page a hash shows. null: no page (the demo's landing page). Case links and #demo open the cases page.
export function routeFor(hash, real) {
  const path = hash.slice(1);
  if (path === 'demo' || path.startsWith('case/')) return 'cases';
  if (path === '') return real ? 'cases' : null;
  return path;
}
