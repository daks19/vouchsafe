import React, { useEffect, useMemo, useRef, useState } from 'react';
import { setHashParam, splitHash } from '../../route';
import { ArrowDown, ArrowUp, Download, Printer, Search } from 'lucide-react';

// One list: native table, search, a sort button in each header, CSV export and Print. A row can open a side panel.
// columns: { key, label, value(row) -> text or number, render?(row), right? }
const cell = (v) => {
  const s = String(v ?? '');
  const safe = /^[=+\-@\t\r]/.test(s) && Number.isNaN(Number(s)) ? `'${s}` : s;  // spreadsheets run a leading = as a formula
  return `"${safe.replaceAll('"', '""')}"`;
};
const tool = 'inline-flex min-h-8 items-center gap-1.5 rounded-lg border border-gray-400 bg-white px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50';

// `detail(row)`: the row opens in place to show more; Escape closes it and returns to its button.
export default function DataTable({ columns, rows, name, empty = 'Nothing here.', emptyAction, rowKey, onOpen, openLabel = 'Open', loading, detail, detailLabel = 'Compare' }) {
  const [sort, setSort] = useState(null);  // [key, 1 | -1]
  // the search lives in the address (?q=), so Back returns to the same rows
  const [query, setTyped] = useState(() => splitHash(window.location.hash).params.get('q') ?? '');
  const setQuery = (v) => { setTyped(v); setHashParam('q', v, ''); };
  const [open, setOpen] = useState(null);
  const shut = (e) => {
    if (e.key !== 'Escape' || !open) return;
    e.stopPropagation();
    const row = e.target.closest('tr');
    (row.dataset.detail ? row.previousElementSibling : row).querySelector('[aria-expanded]')?.focus();
    setOpen(null);
  };
  const q = query.trim().toLowerCase();
  const linked = rowKey ? splitHash(window.location.hash).params.get('row') : null;  // #missing?row=BE/6074: a row Ask pointed at
  const mark = useRef(null);
  const focused = useRef(false);
  useEffect(() => {  // once, when the linked row first shows
    if (!linked || focused.current || !mark.current) return;
    focused.current = true;
    mark.current.scrollIntoView({ block: 'center' });
    mark.current.focus();
  });
  const found = rows.filter((r) => !q || columns.some((c) => String(c.value(r) ?? '').toLowerCase().includes(q)));
  const by = sort && columns.find((c) => c.key === sort[0]).value;
  const shown = useMemo(() => (by ? [...found].sort((a, b) => sort[1] * String(by(a) ?? '').localeCompare(String(by(b) ?? ''), 'en-IN', { numeric: true })) : found), [found, by, sort]);
  const csv = () => {
    const text = [columns.map((c) => cell(c.label)), ...shown.map((r) => columns.map((c) => cell(c.value(r))))].map((l) => l.join(',')).join('\r\n');
    const url = URL.createObjectURL(new Blob(['﻿' + text], { type: 'text/csv' }));
    Object.assign(document.createElement('a'), { href: url, download: `${name}.csv` }).click();
    URL.revokeObjectURL(url);
  };

  // nothing to list: say so, without an empty table and its tools
  if (!rows.length && !loading) return (
    <div className="card flex flex-wrap items-center gap-3 p-4 text-sm text-gray-700">{empty}
      {emptyAction && <a href={emptyAction.href} className="font-semibold text-accent-700 underline">{emptyAction.label}</a>}</div>
  );

  return (
    <div className="card overflow-hidden" aria-busy={loading}>
      <div className="no-print flex flex-wrap items-center gap-2 p-3">
        {rows.length > 8 && <><label className="relative min-w-40 flex-1 max-w-xs">
          <span className="sr-only">Search</span>
          <Search aria-hidden="true" className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
          <input className="form-input-base w-full py-1.5 text-sm" style={{ paddingLeft: '2rem' }} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search" />
        </label>
        <span className="text-sm text-gray-600" role="status">{shown.length} of {rows.length}</span></>}
        <button type="button" className={`${tool} ml-auto`} onClick={csv}><Download aria-hidden="true" className="h-4 w-4" />CSV</button>
        <button type="button" className={tool} onClick={() => window.print()}><Printer aria-hidden="true" className="h-4 w-4" />Print</button>
      </div>
      <div className="relative overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="sr-only">{name}</caption>
          <thead className="bg-gray-50 text-gray-700">
            <tr>
              {columns.map((c) => {
                const on = sort?.[0] === c.key;
                return (
                  <th key={c.key} scope="col" aria-sort={on ? (sort[1] > 0 ? 'ascending' : 'descending') : undefined} className={`px-3 py-2 ${c.right ? 'text-right' : 'text-left'}`}>
                    <button type="button" className="inline-flex min-h-6 items-center gap-1 font-semibold" onClick={() => setSort([c.key, on ? -sort[1] : 1])}>
                      {c.label}{on && (sort[1] > 0 ? <ArrowUp aria-hidden="true" className="h-3 w-3" /> : <ArrowDown aria-hidden="true" className="h-3 w-3" />)}
                    </button>
                  </th>
                );
              })}
              {onOpen && <th className="no-print px-3 py-2"><span className="sr-only">{openLabel}</span></th>}
              {detail && <th className="no-print px-3 py-2"><span className="sr-only">{detailLabel}</span></th>}
            </tr>
          </thead>
          <tbody onKeyDown={detail ? shut : undefined}>
            {shown.map((r, i) => (
              <React.Fragment key={i}>
              <tr ref={linked && rowKey(r) === linked ? mark : undefined} tabIndex={linked && rowKey(r) === linked ? -1 : undefined}
                  aria-current={linked && rowKey(r) === linked ? 'true' : undefined}
                  className={`border-t border-gray-100 align-top focus:outline-2 focus:outline-accent-600 ${linked && rowKey(r) === linked ? 'bg-accent-50' : ''}`}>
                {columns.map((c) => <td key={c.key} className={`px-3 py-2 ${c.right ? 'text-right' : ''}`}>{c.render ? c.render(r) : c.value(r)}</td>)}
                {onOpen && <td className="no-print px-3 py-2 text-right"><button type="button" className={tool} onClick={() => onOpen(r)}>{openLabel}</button></td>}
                {detail && <td className="no-print px-3 py-2 text-right"><button type="button" className={tool} aria-expanded={open === r} onClick={() => setOpen(open === r ? null : r)}>{open === r ? 'Close' : detailLabel}</button></td>}
              </tr>
              {detail && open === r && <tr data-detail="1" className="bg-accent-50"><td colSpan={columns.length + 1 + (onOpen ? 1 : 0)} className="animate-fade-in-up px-3 py-3">{detail(r)}</td></tr>}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
      {!shown.length && (loading
        ? <div className="space-y-3 p-4" role="status"><span className="sr-only">Loading…</span>
            {[0, 1, 2, 3].map((i) => <div key={i} aria-hidden="true" className="skeleton h-4" style={{ width: `${90 - i * 12}%` }} />)}</div>
        : q && rows.length
          ? <p className="flex flex-wrap items-center gap-3 p-4 text-sm text-gray-700">No rows match “{query.trim()}”.
              <button type="button" className="min-h-8 font-semibold text-accent-700 underline" onClick={() => setQuery('')}>Clear search</button></p>
          : <p className="flex flex-wrap items-center gap-3 p-4 text-sm text-gray-700">{empty}
              {emptyAction && <a href={emptyAction.href} className="font-semibold text-accent-700 underline">{emptyAction.label}</a>}</p>)}
    </div>
  );
}
