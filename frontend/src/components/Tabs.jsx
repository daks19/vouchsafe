import React, { useEffect, useRef, useState } from 'react';
import { ListChecks, X } from 'lucide-react';
import { getCase } from '../api';
import { useHash } from '../pages/Today';

const MAX = 8;  // oldest tabs drop off past this, never Today or the one on screen
const PINNED = 'today';
const load = (key) => { try { return JSON.parse(localStorage.getItem(key)) || []; } catch { return []; } };
const save = (key, tabs) => { try { localStorage.setItem(key, JSON.stringify(tabs)); } catch { /* private window */ } };

// Which tab a page address belongs to: a page's path, or 'case/<client>/<case>'.
export const tabFor = (hash) => {
  const path = hash.slice(1);
  if (path === '' || path === 'demo' || /^case\/\d+\/$/.test(path)) return 'cases';
  if (path.startsWith('bill/')) return 'bills';
  if (path.startsWith('supplier/')) return 'suppliers';
  return path;
};

// The pages and cases opened so far, as tabs above the page (desktop and tablet; phones keep the menu row).
// Each tab is only an address: switching opens the page fresh, so its figures are current.
export default function Tabs({ pages, storeKey }) {
  const hash = useHash();
  const [tabs, setTabs] = useState(() => load(storeKey));
  const strip = useRef(null);
  const here = tabFor(hash);
  const page = (id) => pages.find((p) => p.path === id);

  useEffect(() => {  // the page on screen always has a tab; Today is always first
    setTabs((ts) => {
      let next = ts.filter((t) => t.id === PINNED || t.id.startsWith('case/') || page(t.id));
      if (!next.some((t) => t.id === PINNED)) next = [{ id: PINNED }, ...next];
      if (!next.some((t) => t.id === here) && (page(here) || here.startsWith('case/'))) next = [...next, { id: here }];
      while (next.length > MAX) next.splice(next.findIndex((t) => t.id !== PINNED && t.id !== here), 1);
      return next;
    });
  }, [here]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => save(storeKey, tabs), [storeKey, tabs]);
  useEffect(() => {  // a case tab is named after its invoice or supplier, read once from the case
    const t = tabs.find((x) => x.id.startsWith('case/') && !x.title);
    if (!t) return;
    const caseId = decodeURIComponent(t.id.split('/').slice(2).join('/'));
    const name = (title) => setTabs((ts) => ts.map((x) => (x.id === t.id ? { ...x, title } : x)));
    getCase(caseId).then((d) => name(d.facts?.invoice_no || d.facts?.supplier || caseId)).catch(() => name(caseId));
  }, [tabs]);

  const close = (id) => {
    const i = tabs.findIndex((t) => t.id === id);
    const rest = tabs.filter((t) => t.id !== id);
    setTabs(rest);
    if (id === here) window.location.hash = (rest[i] ?? rest[i - 1] ?? { id: PINNED }).id;  // the neighbour takes its place
  };
  const keys = (e, id) => {  // arrows move between tabs; Delete closes one
    const links = [...strip.current.querySelectorAll('a')];
    const i = links.indexOf(e.currentTarget);
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      e.preventDefault();
      links[(i + (e.key === 'ArrowRight' ? 1 : -1) + links.length) % links.length].focus();
    } else if ((e.key === 'Delete' || e.key === 'Backspace') && id !== PINNED) {
      e.preventDefault();
      close(id);
      setTimeout(() => (strip.current.querySelectorAll('a')[Math.max(0, i - 1)])?.focus());
    }
  };

  return (
    <nav aria-label="Open pages" className="no-print hidden border-b border-gray-200 bg-white px-2 md:block">
      <ul ref={strip} className="flex overflow-x-auto">
        {tabs.map((t) => {
          const p = page(t.id), on = t.id === here;
          const Icon = p?.icon ?? ListChecks;
          const title = p?.title ?? t.title ?? 'Case';
          return (
            <li key={t.id} className={`group flex shrink-0 items-center border-b-2 ${on ? 'border-accent-600 bg-accent-50' : 'border-transparent hover:bg-gray-50'}`}>
              <a href={`#${t.id}`} aria-current={on ? 'page' : undefined} onKeyDown={(e) => keys(e, t.id)}
                 title={t.id === PINNED ? undefined : `${title} (Delete closes it)`}
                 className={`flex min-h-10 max-w-[14rem] items-center gap-2 rounded-md px-3 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-600 ${on ? 'text-accent-800' : 'text-gray-700'}`}>
                <Icon aria-hidden="true" className="h-4 w-4 shrink-0" /><span className="truncate">{title}</span>
              </a>
              {t.id !== PINNED && (
                <button type="button" aria-label={`Close ${title}`} onClick={() => close(t.id)}
                        className="mr-1 grid h-8 w-8 place-items-center rounded-md text-gray-500 hover:bg-gray-200 hover:text-gray-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-600">
                  <X aria-hidden="true" className="h-3.5 w-3.5" />
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
