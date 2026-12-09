// Which page a hash shows. null: no page (the demo's landing page). Case links and #demo open the cases page.
export function routeFor(hash, real) {
  const path = hash.slice(1);
  if (path === 'demo' || path.startsWith('case/')) return 'cases';
  if (path.startsWith('bill/')) return 'bills';  // one bill's review, inside the bill inbox
  if (path.startsWith('supplier/')) return 'suppliers';  // one supplier's page, inside vendor chase
  if (path === '') return real ? 'cases' : null;
  return path;
}
