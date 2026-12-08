import React, { useEffect, useRef, useState } from 'react';
import { Search } from 'lucide-react';
import { tabsKey } from '../api';
import Tabs from './Tabs';
import Ask from './Ask';

const link = 'flex min-h-9 items-center gap-2 whitespace-nowrap rounded-lg px-3 text-sm font-semibold';

// The app around every page: left menu (a row on narrow screens) and Ctrl K page search.
export default function Shell({ pages, current, children }) {
  const [query, setQuery] = useState('');
  const dialog = useRef(null);
  const main = useRef(null);
  const last = useRef(current);
  const groups = [...new Set(pages.map((p) => p.group))];
  const found = pages.filter((p) => `${p.title} ${p.group}`.toLowerCase().includes(query.trim().toLowerCase()));
  const open = () => { setQuery(''); if (!dialog.current.open) dialog.current.showModal(); };

  useEffect(() => {
    const on = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); open(); } };
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, []);
  // on a page change: its name in the tab, and focus on its heading
  useEffect(() => {
    const title = pages.find((p) => p.path === current)?.title;
    if (title) document.title = `${title} · Vouchsafe`;
    if (last.current === current) return;
    last.current = current;
    const h1 = main.current.querySelector('h1');
    if (h1) { h1.tabIndex = -1; h1.focus(); }
  }, [current, pages]);

  const item = (p, onClick) => (
    <a key={p.path} href={`#${p.path}`} onClick={onClick} aria-current={p.path === current ? 'page' : undefined}
       className={`${link} ${p.path === current ? 'bg-accent-100 text-accent-800' : 'text-gray-700 hover:bg-gray-100'}`}>
      <p.icon aria-hidden="true" className="h-4 w-4 shrink-0" />{p.title}
    </a>
  );

  return (
    <div className="min-[1100px]:grid min-[1100px]:grid-cols-[12rem_minmax(0,1fr)]">
      <nav aria-label="Pages" className="no-print relative flex items-center gap-1 overflow-x-auto border-b border-gray-200 bg-white p-2 min-[1100px]:sticky min-[1100px]:top-0 min-[1100px]:h-screen min-[1100px]:overflow-y-auto min-[1100px]:flex-col min-[1100px]:items-stretch min-[1100px]:border-b-0 min-[1100px]:border-r min-[1100px]:p-3">
        {groups.map((g) => (
          <React.Fragment key={g}>
            <p className="hidden px-3 pb-1 pt-3 text-xs font-semibold text-gray-500 min-[1100px]:block">{g}</p>
            {pages.filter((p) => p.group === g).map((p) => item(p))}
          </React.Fragment>
        ))}
        <button type="button" onClick={open} aria-keyshortcuts="Control+K"
                className={`${link} order-first border border-gray-300 text-gray-600 hover:bg-gray-50 min-[1100px]:order-none min-[1100px]:mt-auto`}>
          <Search aria-hidden="true" className="h-4 w-4" /><span className="sr-only min-[640px]:not-sr-only">Search</span> <kbd className="ml-auto hidden text-xs text-gray-500 min-[1100px]:inline">Ctrl K</kbd>
        </button>
        <Ask className={`${link} order-first border border-accent-300 bg-accent-50 text-accent-800 hover:bg-accent-100 min-[1100px]:order-none`} />
      </nav>
      <dialog ref={dialog} aria-label="Go to a page" className="m-auto mt-24 w-[min(28rem,90vw)] rounded-xl p-3 shadow-xl backdrop:bg-black/30">
        <form onSubmit={(e) => { e.preventDefault(); if (found[0]) { dialog.current.close(); window.location.hash = found[0].path; } }}>
          <input autoFocus aria-label="Search pages" placeholder="Search pages" className="form-input-base w-full"
                 value={query} onChange={(e) => setQuery(e.target.value)} />
        </form>
        <div className="mt-2 space-y-1">
          {found.map((p) => item(p, () => dialog.current.close()))}
          {!found.length && <p className="px-3 py-2 text-sm text-gray-600">No page matches.</p>}
        </div>
      </dialog>
      <div ref={main} className="min-w-0"><Tabs key={tabsKey()} storeKey={tabsKey()} pages={pages} />{children}</div>
    </div>
  );
}
