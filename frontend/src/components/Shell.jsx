import React, { useEffect, useRef, useState } from 'react';
import { MoreHorizontal, Search } from 'lucide-react';
import { caseHref, getCases, tabsKey } from '../api';
import { ALIASES } from '../aliases';
import { rank } from '../search';
import Tabs from './Tabs';
import Ask from './Ask';
import SessionLine from './SessionLine';

const link = 'flex min-h-9 items-center gap-2 whitespace-nowrap rounded-lg px-3 text-sm font-semibold';
const MAC = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform ?? '');
const SHORTCUTS = [
  { id: 's-you', label: 'Cases waiting on you', href: '#cases?show=you', words: ['needs me', 'approve'] },
  { id: 's-shop', label: 'Waiting on the shop', href: '#today?show=shop', words: ['shop', 'reply'] },
];

// The app around every page: left menu (a row on narrow screens, with the rest under More) and Ctrl K search.
export default function Shell({ pages, current, children }) {
  const [query, setQuery] = useState('');
  const [cases, setCases] = useState([]);
  const [active, setActive] = useState(0);
  const dialog = useRef(null);
  const more = useRef(null);
  const moreBtn = useRef(null);
  const opener = useRef(null);  // what had focus before the search opened: it gets focus back
  const main = useRef(null);
  const last = useRef(current);
  const groups = [...new Set(pages.map((p) => p.group))];
  const here = pages.find((p) => p.path === current);

  const entries = [
    ...pages.map((p) => ({ id: p.path, label: p.title, href: `#${p.path}`, group: p.group, kind: 'page', words: ALIASES[p.path] ?? [],
      suggest: p.group === here?.group })),
    ...SHORTCUTS.map((x) => ({ ...x, group: 'Shortcuts', kind: 'shortcut', suggest: true })),
    ...cases.map((c) => ({ id: c.case_id, label: c.title, href: caseHref(c.case_id), group: 'Cases', kind: 'case',
      words: [c.title.split(' ').at(-1)], suggest: ['waiting_approval', 'waiting_ca', 'needs_retry'].includes(c.status) })),
  ];
  const found = rank(entries, query, { group: here?.group }).slice(0, 12);
  const open = () => {
    opener.current = document.activeElement;
    setQuery(''); setActive(0);
    getCases().then((d) => setCases(d.cases)).catch(() => setCases([]));
    if (!dialog.current.open) dialog.current.showModal();
  };
  const go = (e) => { if (e) { dialog.current.close(); window.location.hash = e.href.slice(1); } };
  const onKey = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((i) => Math.min(i + 1, found.length - 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((i) => Math.max(i - 1, 0)); }
    else if (e.key === 'Enter') { e.preventDefault(); go(found[active]); }
  };

  useEffect(() => {
    const on = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); open(); } };
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, []);
  // closing the search (Escape or a choice) returns focus to where it was
  useEffect(() => {
    const d = dialog.current;
    const back = () => { if (opener.current?.isConnected) opener.current.focus(); };
    d.addEventListener('close', back);
    return () => d.removeEventListener('close', back);
  }, []);
  // the More panel sits under its button; closing it by Escape or a click outside returns focus to the button
  useEffect(() => {
    const m = more.current;
    const on = (e) => {
      if (e.newState === 'open') {
        const r = moreBtn.current.getBoundingClientRect();
        Object.assign(m.style, { top: `${r.bottom + 4}px`, left: `${Math.max(8, Math.min(r.left, window.innerWidth - m.offsetWidth - 8))}px` });
      } else if (m.contains(document.activeElement) || document.activeElement === document.body) moreBtn.current.focus();
    };
    m.addEventListener('toggle', on);
    return () => m.removeEventListener('toggle', on);
  }, []);
  useEffect(() => { window.scrollTo(0, 0); }, []);  // arriving from the landing page: start at the top
  // on a page change: its name in the tab, and focus on its heading
  useEffect(() => {
    const title = pages.find((p) => p.path === current)?.title;
    if (title) document.title = `${title} · Vouchsafe`;
    if (last.current === current) return;
    last.current = current;
    const h1 = main.current.querySelector('h1');
    window.scrollTo(0, 0);  // a new page starts at its top, not where the last one was scrolled
    if (h1) { h1.tabIndex = -1; h1.focus({ preventScroll: true }); }
  }, [current, pages]);

  const item = (p, onClick, extra = '') => (
    <a key={p.path} href={`#${p.path}`} onClick={onClick} aria-current={p.path === current ? 'page' : undefined}
       className={`${link} ${p.path === current ? 'bg-accent-100 text-accent-800' : 'text-gray-700 hover:bg-gray-100'} ${extra}`}>
      <p.icon aria-hidden="true" className="h-4 w-4 shrink-0" />{p.title}
    </a>
  );
  // on a narrow screen the row keeps the daily pages and the one on screen; the rest are under More
  const daily = (p) => (p.group === 'Work' || p.path === current ? '' : 'max-[1099px]:hidden');

  return (
    <div className="min-[1100px]:grid min-[1100px]:grid-cols-[12rem_minmax(0,1fr)]">
      <nav aria-label="Pages" className="no-print relative flex items-center gap-1 overflow-x-auto border-b border-gray-200 bg-white p-2 min-[1100px]:sticky min-[1100px]:top-0 min-[1100px]:h-screen min-[1100px]:overflow-y-auto min-[1100px]:flex-col min-[1100px]:items-stretch min-[1100px]:border-b-0 min-[1100px]:border-r min-[1100px]:p-3">
        {groups.map((g) => (
          <React.Fragment key={g}>
            <p className="hidden px-3 pb-1 pt-3 text-xs font-semibold text-gray-500 min-[1100px]:block">{g}</p>
            {pages.filter((p) => p.group === g).map((p) => item(p, undefined, daily(p)))}
          </React.Fragment>
        ))}
        <button type="button" onClick={open} aria-keyshortcuts="Control+K"
                className={`${link} order-first border border-gray-300 text-gray-600 hover:bg-gray-50 min-[1100px]:order-none min-[1100px]:mt-auto`}>
          <Search aria-hidden="true" className="h-4 w-4" /><span className="sr-only min-[640px]:not-sr-only">Search</span> <kbd className="ml-auto hidden text-xs text-gray-600 min-[640px]:inline">{MAC ? '⌘K' : 'Ctrl K'}</kbd>
        </button>
        <Ask key={tabsKey()} className={`${link} order-first border border-accent-300 bg-accent-50 text-accent-800 hover:bg-accent-100 min-[1100px]:order-none`} />
        <button ref={moreBtn} type="button" popoverTarget="more-menu" aria-label="More pages"
                className={`${link} order-first border border-gray-300 text-gray-700 hover:bg-gray-50 min-[1100px]:hidden`}>
          <MoreHorizontal aria-hidden="true" className="h-4 w-4" />More
        </button>
      </nav>
      <div ref={more} id="more-menu" popover="auto" aria-label="More pages"
           className="m-0 max-h-[70vh] w-60 overflow-y-auto rounded-xl border border-gray-200 bg-white p-2 shadow-xl">
        {groups.filter((g) => g !== 'Work').map((g) => (
          <React.Fragment key={g}>
            <p className="px-3 pb-1 pt-2 text-xs font-semibold text-gray-600">{g}</p>
            {pages.filter((p) => p.group === g).map((p) => item(p, () => more.current.hidePopover()))}
          </React.Fragment>
        ))}
      </div>
      <dialog ref={dialog} aria-label="Search pages and cases" className="m-auto mt-24 w-[min(30rem,92vw)] rounded-xl p-3 shadow-xl backdrop:bg-black/30">
        <input autoFocus role="combobox" aria-expanded="true" aria-controls="search-list" aria-autocomplete="list"
               aria-activedescendant={found[active] ? `sr-${found[active].kind}-${found[active].id}` : undefined}
               aria-label="Search pages and cases" placeholder="Pages, 2B, ITC, 3B, a supplier or invoice" className="form-input-base w-full"
               value={query} onChange={(e) => { setQuery(e.target.value); setActive(0); }} onKeyDown={onKey} />
        <ul id="search-list" role="listbox" aria-label={query.trim() ? 'Results' : 'Suggestions'} className="mt-2 space-y-1">
          {found.map((e, i) => (
            <li key={`${e.kind}-${e.id}`} id={`sr-${e.kind}-${e.id}`} role="option" aria-selected={i === active}
                onMouseMove={() => setActive(i)} onClick={() => go(e)}
                className={`${link} cursor-pointer justify-between ${i === active ? 'bg-accent-100 text-accent-900' : 'text-gray-800'}`}>
              <span className="truncate">{e.label}</span><span className="shrink-0 text-xs font-normal text-gray-600">{e.group}</span>
            </li>
          ))}
          {!found.length && <li className="px-3 py-2 text-sm text-gray-600">Nothing matches “{query}”. Try a page name, 2B, ITC or an invoice number.</li>}
        </ul>
        <p className="mt-2 px-1 text-xs text-gray-600">↑ ↓ to move, Enter to open, Esc to close</p>
      </dialog>
      <div ref={main} className="min-w-0">{current !== 'today' && current !== 'portfolio' && <SessionLine />}<Tabs key={tabsKey()} storeKey={tabsKey()} pages={pages} /><div className="vt-page">{children}</div></div>
    </div>
  );
}
