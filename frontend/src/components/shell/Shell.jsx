import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, LogOut, MoreHorizontal, Search, Settings } from 'lucide-react';
import { caseHref, getCases, getMyClients, getToday, tabsKey } from '../../api';
import { ALIASES } from '../../aliases';
import { rank } from '../../search';
import Tabs from './Tabs';
import Ask from './Ask';
import Replies from './Replies';
import { useHash } from '../../pages/work/Today';
import Calendar from './Calendar';
import { ClientPick } from './AccountBar';

// a phone gets a tab bar at the thumb (icon over label); a laptop gets a sidebar
const link = 'flex min-h-10 min-w-10 shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg px-3 text-sm font-semibold max-[639px]:min-w-16 max-[639px]:flex-col max-[639px]:gap-0.5 max-[639px]:px-1 max-[639px]:py-1 max-[639px]:text-[0.6875rem] max-[639px]:leading-tight min-[1100px]:min-h-9 min-[1100px]:justify-start';
const MAC = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform ?? '');
const DAILY = ['today', 'cases'];
const FOLDS = ['Tools', 'Records'];
const KINDS = [[null, 'All'], ['case', 'Invoices and cases'], ['client', 'Clients'], ['page', 'Pages']];
const WHOSE = { you: 'needs your decision', shop: 'waiting for the shop', supplier: 'waiting for the supplier' };
const SHORTCUTS = [
  { id: 's-you', label: 'Cases waiting on you', href: '#cases?show=you', words: ['needs me', 'approve'] },
  { id: 's-shop', label: 'Waiting on the shop', href: '#today?show=shop', words: ['shop', 'reply'] },
];

// The app around every page: a header across the top (brand, client, search, settings, account, laid out like the big
// shopping sites people already know), the left menu under it (a row on narrow screens, the rest under More), the
// open-case tabs over the page, and Ask as a round button in the bottom right corner.
export default function Shell({ pages, current, account, children }) {
  // what was typed and filtered is kept for the tab, so Back and reopening return to it
  const [query, setTyped] = useState(() => sessionStorage.getItem('vs-search') ?? '');
  const setQuery = (v) => { sessionStorage.setItem('vs-search', v); setTyped(v); };
  const [kind, setKind] = useState(null);
  const [cases, setCases] = useState([]);
  const [across, setAcross] = useState([]);  // open cases across every client this person can see
  const [clients, setClients] = useState([]);
  const [active, setActive] = useState(0);
  const [unfolded, setUnfolded] = useState({});
  const dialog = useRef(null);
  const more = useRef(null);
  const moreBtn = useRef(null);
  const opener = useRef(null);  // what had focus before the search opened: it gets focus back
  const main = useRef(null);
  const body = useRef(null);  // the page itself, past the menu and the open-case tabs
  const last = useRef(current);
  const groups = [...new Set(pages.map((p) => p.group))];
  const hash = useHash();
  const here = pages.find((p) => p.path === current);

  // A result names the invoice, the supplier and the client before it is opened. Only what the server lets this
  // person see: today's open cases across their clients, then this client's own list (closed ones included).
  const open_ = new Set(across.map((x) => x.link));
  const clientName = (href) => clients.find((c) => href.startsWith(`#case/${c.id}/`))?.name;
  const entries = [
    ...across.map((x) => ({ id: x.link, label: [x.invoice_no, x.supplier].filter(Boolean).join(' · '), sub: `${x.client}, ${WHOSE[x.waits_on]}`,
      href: x.link, group: 'Cases', kind: 'case', words: [x.invoice_no, x.supplier, x.client], suggest: x.waits_on === 'you' })),
    ...cases.filter((c) => !open_.has(caseHref(c.case_id))).map((c) => ({ id: c.case_id, label: c.title, sub: clientName(caseHref(c.case_id)) ?? '',
      href: caseHref(c.case_id), group: 'Cases', kind: 'case', words: [c.title.split(' ').at(-1)], suggest: false })),
    ...clients.map((c) => ({ id: `client-${c.id}`, label: c.name, sub: 'Client', href: `#case/${c.id}/`, group: 'Clients', kind: 'client', words: [], suggest: false })),
    ...pages.map((p) => ({ id: p.path, label: p.title, href: `#${p.path}`, group: p.group, kind: 'page', words: ALIASES[p.path] ?? [],
      suggest: p.group === here?.group })),
    ...SHORTCUTS.map((x) => ({ ...x, group: 'Shortcuts', kind: 'shortcut', suggest: true })),
  ];
  const found = rank(kind ? entries.filter((e) => e.kind === kind) : entries, query, { group: here?.group }).slice(0, 12);
  const listed = !query.trim() && kind ? entries.filter((e) => e.kind === kind).slice(0, 12) : found;
  const open = () => {
    opener.current = document.activeElement;
    setActive(0);
    getCases().then((d) => setCases(d.cases)).catch(() => setCases([]));
    getToday().then((d) => setAcross([...d.needs_you, ...d.waiting])).catch(() => setAcross([]));
    getMyClients().then(setClients).catch(() => setClients([]));
    if (!dialog.current.open) dialog.current.showModal();
    dialog.current.querySelector('input').select();  // typing replaces the last search
  };
  const go = (e) => { if (e) { dialog.current.close(); window.location.hash = e.href.slice(1); } };
  const onKey = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((i) => Math.min(i + 1, listed.length - 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((i) => Math.max(i - 1, 0)); }
    else if (e.key === 'Enter') { e.preventDefault(); go(listed[active]); }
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
        const up = r.top > window.innerHeight / 2;  // from the tab bar, the menu opens upwards
        Object.assign(m.style, { top: up ? 'auto' : `${r.bottom + 4}px`, bottom: up ? `${window.innerHeight - r.top + 4}px` : 'auto',
          left: `${Math.max(8, Math.min(r.left, window.innerWidth - m.offsetWidth - 8))}px` });
      } else if (m.contains(document.activeElement) || document.activeElement === document.body) moreBtn.current.focus();
    };
    m.addEventListener('toggle', on);
    return () => m.removeEventListener('toggle', on);
  }, []);
  useEffect(() => { window.scrollTo(0, 0); }, []);  // arriving from the landing page: start at the top
  // on a page change: its name in the tab, and focus on its heading
  useEffect(() => {
    const open = hash.match(/^#case\/\d+\/([^?]+)/);  // an open case names itself: "Case CPM/3113"
    const title = open ? `Case ${decodeURIComponent(open[1]).split(/[|:]/).pop()}` : pages.find((p) => p.path === current)?.title;
    if (title) document.title = `${title} · Vouchsafe`;
    if (last.current === current) return;
    last.current = current;
    const h1 = main.current.querySelector('h1');
    window.scrollTo(0, 0);  // a new page starts at its top, not where the last one was scrolled
    if (h1) { h1.tabIndex = -1; h1.focus({ preventScroll: true }); }
  }, [current, pages, hash]);

  const item = (p, onClick, extra = '') => (
    <a key={p.path} href={`#${p.path}`} onClick={onClick} aria-current={p.path === current ? 'page' : undefined}
       className={`${link} ${p.path === current ? 'bg-accent-100 text-accent-800' : 'text-gray-700 hover:bg-gray-100'} ${extra}`}>
      <p.icon aria-hidden="true" className="h-4 w-4 shrink-0" />{p.title}
    </a>
  );
  // a narrow screen's row keeps the two daily pages (a tablet also the one on screen); the rest are under More
  const daily = (p) => (DAILY.includes(p.path) ? '' : p.path === current ? 'max-[639px]:hidden' : 'max-[1099px]:hidden');
  // on a wide screen the occasional groups start folded; the one you are in stays open
  const folded = (g) => FOLDS.includes(g) && !unfolded[g] && here?.group !== g;

  const openTabsKey = `vs-open-tabs-${account?.me.id ?? 'offline'}`;
  return (
    <div className="max-[639px]:pb-20">
      {/* a button, not a link: the address's "#" names the page here */}
      <button type="button" className="skip no-print" onClick={() => body.current.focus()}>Skip to the page</button>
      <header className="no-print relative z-30 flex h-[4.5rem] items-center gap-3 bg-[var(--muted)] px-3 text-[var(--paper)] sm:gap-5 sm:px-6">
        <a href="#today" className="flex shrink-0 items-center gap-3 rounded-lg px-1 focus-visible:outline-[var(--paper)]">
          <img src="/logo.png" alt="" width="44" height="44" className="h-11 w-11 rounded-full ring-2 ring-[var(--paper)]/70" />
          <span className="font-display text-[1.75rem] font-bold tracking-tight max-[479px]:sr-only">Vouchsafe</span>
        </a>
        {account?.clients.length > 0 && <div className="hidden md:max-[1099px]:block"><ClientPick account={account} id="client-pick-top" /></div>}
        <div className="ml-auto hidden md:block"><Calendar /></div>
        <button type="button" onClick={open} aria-keyshortcuts="Control+K"
                className="ml-auto flex h-11 min-w-11 items-center gap-2 rounded-full bg-[var(--paper)] px-4 text-sm text-gray-600 shadow-sm hover:bg-white md:ml-0 md:w-[22rem] lg:w-[26rem]">
          <Search aria-hidden="true" className="h-5 w-5 shrink-0 text-[var(--ink)]" />
          <span className="hidden truncate sm:inline">Search invoices, suppliers, clients</span>
          <kbd className="ml-auto hidden rounded border border-gray-300 px-1.5 text-xs text-gray-600 lg:inline">{MAC ? '⌘K' : 'Ctrl K'}</kbd>
        </button>
        <nav aria-label="Account" className="flex shrink-0 items-center gap-1">
          {account && <Replies />}
          <a href="#settings" aria-label="Settings" className="grid h-11 w-11 place-items-center rounded-full hover:bg-white/15"><Settings aria-hidden="true" className="h-5 w-5" /></a>
          {account && (!account.sample || account.me?.demo_in) && (
            <>
              <span className="hidden flex-col px-2 text-sm leading-tight lg:flex"><span className="text-xs opacity-80">Signed in as</span><span className="font-semibold">{account.me.name}</span></span>
              <button type="button" onClick={account.onSignOut} className="flex h-11 min-w-11 items-center justify-center gap-1.5 rounded-full px-2 hover:bg-white/15 lg:px-3"><LogOut aria-hidden="true" className="h-5 w-5" /><span className="max-lg:sr-only text-sm font-semibold">Sign out</span></button>
            </>
          )}
        </nav>
      </header>
      <div className="min-[1100px]:grid min-[1100px]:grid-cols-[13rem_minmax(0,1fr)]">
      <nav aria-label="Pages" className="material no-print relative flex items-center gap-1 overflow-x-auto border-b border-gray-200 p-2 max-[639px]:fixed max-[639px]:inset-x-0 max-[639px]:bottom-0 max-[639px]:z-40 max-[639px]:justify-around max-[639px]:border-b-0 max-[639px]:border-t max-[639px]:pb-[max(0.5rem,env(safe-area-inset-bottom))] min-[1100px]:sticky min-[1100px]:top-0 min-[1100px]:h-screen min-[1100px]:overflow-y-auto min-[1100px]:flex-col min-[1100px]:items-stretch min-[1100px]:border-b-0 min-[1100px]:border-r min-[1100px]:p-3">
        {groups.map((g) => (
          <React.Fragment key={g}>
            {FOLDS.includes(g)
              ? <button type="button" aria-expanded={!folded(g)} onClick={() => setUnfolded((u) => ({ ...u, [g]: !u[g] }))}
                        className="hidden min-h-8 items-center justify-between rounded-lg px-3 pt-1 text-xs font-semibold text-gray-600 hover:bg-gray-100 min-[1100px]:flex">
                  {g}<ChevronDown aria-hidden="true" className={`h-3.5 w-3.5 transition-transform duration-150 ${folded(g) ? '-rotate-90' : ''}`} />
                </button>
              : g !== 'Admin' && <p className="hidden px-3 pb-1 pt-4 text-xs font-semibold text-gray-600 min-[1100px]:block">{g}</p>}
            {g === 'Client' && account?.clients.length > 0 && <div className="hidden px-1 pb-1.5 min-[1100px]:block"><ClientPick account={account} className="w-full text-sm" /></div>}
            {pages.filter((p) => p.group === g).map((p) => item(p, undefined, `${daily(p)} ${folded(g) ? 'min-[1100px]:hidden' : ''} ${g === 'Admin' ? 'min-[1100px]:mt-auto' : ''}`))}
          </React.Fragment>
        ))}
        <button ref={moreBtn} type="button" popoverTarget="more-menu" aria-label="More pages"
                className={`${link} max-[1099px]:order-last border border-gray-300 text-gray-700 hover:bg-gray-50 max-[639px]:border-0 min-[1100px]:hidden ${DAILY.includes(current) ? '' : 'max-[639px]:bg-accent-100 max-[639px]:text-accent-800'}`}>
          <MoreHorizontal aria-hidden="true" className="h-4 w-4" /><span>More</span>
        </button>
      </nav>
      <div ref={more} id="more-menu" popover="auto" aria-label="More pages"
           className="m-0 max-h-[70vh] w-60 overflow-y-auto rounded-xl border border-gray-200 bg-white p-2 shadow-xl">
        {groups.map((g) => (
          <React.Fragment key={g}>
            <p className="px-3 pb-1 pt-2 text-xs font-semibold text-gray-600">{g}</p>
            {pages.filter((p) => p.group === g && !DAILY.includes(p.path)).map((p) => item(p, () => more.current.hidePopover()))}
          </React.Fragment>
        ))}
      </div>
      <dialog ref={dialog} aria-label="Search" className="animate-fade-in-up m-auto mt-16 w-[min(34rem,94vw)] rounded-xl p-3 shadow-xl backdrop:bg-black/30 sm:mt-24">
        <input autoFocus role="combobox" aria-expanded="true" aria-controls="search-list" aria-autocomplete="list"
               aria-activedescendant={listed[active] ? `sr-${listed[active].kind}-${listed[active].id}` : undefined}
               aria-label="Search invoices, suppliers, clients and pages" placeholder="Invoice number, supplier or client" className="form-input-base w-full"
               value={query} onChange={(e) => { setQuery(e.target.value); setActive(0); }} onKeyDown={onKey} />
        <div role="group" aria-label="Show only" className="mt-2 flex flex-wrap gap-1.5">
          {KINDS.map(([k, label]) => (
            <button key={label} type="button" aria-pressed={kind === k} onClick={() => { setKind(k); setActive(0); dialog.current.querySelector('input').focus(); }}
                    className={`min-h-9 rounded-full border px-3 text-xs font-semibold ${kind === k ? 'border-accent-800 bg-accent-800 text-white' : 'border-gray-300 text-gray-700 hover:bg-gray-50'}`}>{label}</button>
          ))}
          {(query || kind) && <button type="button" className="ml-auto min-h-9 text-xs font-semibold text-accent-700 underline" onClick={() => { setQuery(''); setKind(null); setActive(0); dialog.current.querySelector('input').focus(); }}>Clear</button>}
        </div>
        <ul id="search-list" role="listbox" aria-label={query.trim() ? 'Results' : 'Suggestions'} className="mt-2 max-h-[55vh] space-y-1 overflow-y-auto">
          {listed.map((e, i) => (
            <li key={`${e.kind}-${e.id}`} id={`sr-${e.kind}-${e.id}`} role="option" aria-selected={i === active}
                onMouseMove={() => setActive(i)} onClick={() => go(e)}
                className={`flex min-h-10 cursor-pointer items-center justify-between gap-3 rounded-lg px-3 py-1.5 text-sm ${i === active ? 'bg-accent-100 text-accent-900' : 'text-gray-800'}`}>
              <span className="min-w-0"><span className="block truncate font-semibold">{e.label}</span>{e.sub && <span className="block truncate text-xs text-gray-600">{e.sub}</span>}</span>
              <span className="shrink-0 text-xs text-gray-600">{e.group}</span>
            </li>
          ))}
          {!listed.length && <li className="px-3 py-2 text-sm text-gray-600">Nothing matches “{query}”{kind ? ' in this filter' : ''}. Search covers open cases across your clients, this client's closed cases, client names and pages.</li>}
        </ul>
        <p className="mt-2 px-1 text-xs text-gray-600">↑ ↓ to move, Enter to open, Esc to close</p>
      </dialog>
      <div ref={main} className="min-w-0">
        <Tabs key={openTabsKey} storeKey={openTabsKey} pages={pages} account={account} />
        <div ref={body} tabIndex={-1} className="vt-page pb-24 focus:outline-none">{children}</div>
      </div>
      </div>
      <Ask key={tabsKey()} className="no-print fixed bottom-6 right-6 z-40 inline-flex h-14 items-center gap-2 rounded-full bg-[var(--ink)] px-5 font-semibold text-[var(--paper)] shadow-lg hover:bg-accent-900 max-[639px]:bottom-24 max-[639px]:right-4 max-[639px]:w-14 max-[639px]:justify-center max-[639px]:px-0 max-[639px]:[&>span]:sr-only" />
    </div>
  );
}
