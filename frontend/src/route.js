// '#today?show=shop' -> the page path and its parameters. Filters live in the address, so Back restores them.
export function splitHash(hash) {
  const [path, query = ''] = hash.replace(/^#/, '').split('?');
  return { path, params: new URLSearchParams(query) };
}
// Rewrite one parameter of the current address without a new history entry; the default value leaves no trace.
export function setHashParam(key, value, fallback) {
  const { path, params } = splitHash(window.location.hash);
  if (value === fallback) params.delete(key); else params.set(key, value);
  const q = params.toString();
  history.replaceState(null, '', `#${path}${q ? `?${q}` : ''}`);
}
// decodeURIComponent throws on a hand-typed '%': null instead of a crash.
export function safeDecode(s) {
  try { return decodeURIComponent(s); } catch { return null; }
}
// Which tab a page address belongs to: a page's path, or 'case/<client>/<case>'.
export function tabFor(hash) {
  const { path } = splitHash(hash);
  if (path === '' || path === 'demo' || path === 'quick' || /^case\/\d+\/$/.test(path)) return 'cases';
  if (path.startsWith('bill/')) return 'bills';
  if (path.startsWith('supplier/')) return 'suppliers';
  return path;
}

// A tab keeps the client's address even after the sidebar picker moves to another client.
export function tabHref(hash, clientId) {
  const { path, params } = splitHash(hash);
  const page = tabFor(hash);
  const target = path === 'quick' || path === 'demo' || !path ? 'cases' : path;
  params.delete('guide');
  if (clientId && !['today', 'portfolio'].includes(page) && !path.startsWith('case/') && !params.has('client')) {
    params.set('client', clientId);
  }
  const query = params.toString();
  return `#${target}${query ? `?${query}` : ''}`;
}
// Which page a hash shows. null: no page (the demo's landing page). Case links and #demo open the cases page.
export function routeFor(hash, real) {
  const { path } = splitHash(hash);
  if (path === 'demo' || path === 'quick' || path.startsWith('case/')) return 'cases';
  if (path.startsWith('bill/')) return 'bills';  // one bill's review, inside the bill inbox
  if (path.startsWith('supplier/')) return 'suppliers';  // one supplier's page, inside vendor chase
  if (path === '') return real ? 'cases' : null;
  return path;
}
