import React, { useEffect, useRef, useState } from 'react';
import { ListChecks, X } from 'lucide-react';
import { getCase } from '../../api';
import { useHash } from '../../pages/work/Today';
import { safeDecode, splitHash, tabFor, tabHref } from '../../route';

const PINNED = 'today';
const read = (key) => {
  try {
    const tabs = JSON.parse(localStorage.getItem(key));
    return Array.isArray(tabs) ? tabs : null;
  } catch { return null; }
};
const save = (key, tabs) => { try { localStorage.setItem(key, JSON.stringify(tabs)); } catch { /* private window */ } };
const casePath = /^case\/(\d+)\/(.+)$/;

function load(storeKey, account, pages) {
  const stored = read(storeKey) ?? (account
    ? account.clients.flatMap((c) => read(`vs-tabs-/api/w/${c.id}`) ?? [])
    : read('vs-tabs-demo') ?? []);
  const tabs = new Map([[PINNED, { id: PINNED, href: '#today' }]]);
  for (const t of stored) {
    if (typeof t?.id !== 'string') continue;
    const c = t.id.match(casePath);
    if (c ? (account ? !account.clients.some((client) => client.id === Number(c[1])) : c[1] !== '0') : !pages.some((p) => p.path === t.id)) continue;
    const href = typeof t.href === 'string' && t.href.startsWith('#') && tabFor(t.href) === t.id ? t.href : `#${t.id}`;
    tabs.set(t.id, { id: t.id, href, title: typeof t.title === 'string' ? t.title : undefined });
  }
  return [...tabs.values()];
}

// One tab per opened page or case. Selecting a page loads its current data at the saved address.
export default function Tabs({ pages, storeKey, account }) {
  const hash = useHash();
  const [tabs, setTabs] = useState(() => load(storeKey, account, pages));
  const strip = useRef(null);
  const focusAfterClose = useRef(null);
  const here = tabFor(hash);
  const page = (id) => pages.find((p) => p.path === id);
  const caseMatch = here.match(casePath);
  const clientId = account?.clientId ?? 0;
  const href = tabHref(hash, clientId);
  const shouldOpen = Boolean((caseMatch || page(here)) && !['quick', 'demo'].includes(splitHash(hash).path));

  useEffect(() => {
    if (!shouldOpen) return;
    setTabs((ts) => {
      const tab = ts.find((t) => t.id === here);
      if (!tab) return [...ts, { id: here, href }];
      return tab.href === href ? ts : ts.map((t) => t.id === here ? { ...t, href } : t);
    });
  }, [here, href, shouldOpen]);
  useEffect(() => save(storeKey, tabs), [storeKey, tabs]);
  const active = tabs.find((t) => t.id === here);
  const caseId = Number(caseMatch?.[1]) === clientId ? safeDecode(caseMatch[2]) : null;
  useEffect(() => {
    if (!caseId || !active || active.title) return;
    let cancelled = false;
    const short = caseId.includes('|') ? caseId.split('|').at(-1) : 'Case';
    const name = (title) => {
      if (!cancelled) setTabs((ts) => ts.map((t) => t.id === here ? { ...t, title } : t));
    };
    getCase(caseId).then((d) => name(d.facts?.invoice_no || d.facts?.supplier || short)).catch(() => name(short));
    return () => { cancelled = true; };
  }, [caseId, here, active]);

  useEffect(() => {
    const list = strip.current;
    const current = list.querySelector('[aria-current="page"]');
    if (current) {
      const item = current.parentElement;
      if (item.offsetLeft < list.scrollLeft) list.scrollLeft = item.offsetLeft;
      else if (item.offsetLeft + item.offsetWidth > list.scrollLeft + list.clientWidth) {
        list.scrollLeft = item.offsetLeft + item.offsetWidth - list.clientWidth;
      }
    }
    if (focusAfterClose.current) {
      Array.from(list.querySelectorAll('a')).find((link) => link.dataset.tabId === focusAfterClose.current)?.focus({ preventScroll: true });
      focusAfterClose.current = null;
    }
  }, [here, tabs]);

  const close = (id) => {
    const i = tabs.findIndex((t) => t.id === id);
    const rest = tabs.filter((t) => t.id !== id);
    const neighbour = rest[i] ?? rest[i - 1];
    focusAfterClose.current = neighbour.id;
    setTabs(rest);
    if (id === here) window.location.replace(neighbour.href);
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
    }
  };

  return (
    <nav aria-label="Open tabs" className="no-print border-b border-gray-200 bg-white px-2">
      <ul ref={strip} className="relative flex overflow-x-auto">
        {tabs.map((t) => {
          const p = page(t.id), on = t.id === here;
          const Icon = p?.icon ?? ListChecks;
          const title = p?.title ?? t.title ?? 'Case';
          return (
            <li key={t.id} className={`group flex shrink-0 items-center border-b-2 ${on ? 'border-accent-600 bg-accent-50' : 'border-transparent hover:bg-gray-50'}`}>
              <a href={t.href} data-tab-id={t.id} aria-current={on ? 'page' : undefined} onKeyDown={(e) => keys(e, t.id)}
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
