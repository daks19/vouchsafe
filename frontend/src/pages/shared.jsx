// Shared helpers for the data pages.
import React, { useCallback, useEffect, useState } from 'react';
import { call, caseHref } from '../api';
import { ArrowRight, Scale, Store, Truck } from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import { istDate, istTime } from '../status';

const inr = (digits) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: digits, maximumFractionDigits: 2 });
const INR0 = inr(0), INR2 = inr(2);
export const money = (v) => (v == null ? '' : (/\.\d*[1-9]/.test(String(v)) ? INR2 : INR0).format(v));  // ₹41,439.50, ₹8,100
// "102026" -> "October 2026"
export const monthOf = (p) => (p?.length === 6 ? new Date(Number(p.slice(2)), Number(p.slice(0, 2)) - 1, 1).toLocaleString('en-IN', { month: 'long', year: 'numeric' }) : '');
export const isZero = (v) => v == null || /^-?0(\.0+)?$/.test(String(v));
export const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const dmy = (iso) => iso?.split('-').reverse().join('-') ?? '';
export const shortDate = (iso) => (iso ? new Date(`${iso}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '');
// "Tomorrow · 20 Nov", "In 6 days · 25 Nov", "2 days late · 18 Nov": the date, said once
export const dueIn = (days, iso) => {
  if (days == null || !iso) return '';
  const d = shortDate(iso);
  return `${days === 0 ? 'Today' : days === 1 ? 'Tomorrow' : days > 0 ? `In ${days} days` : `${plural(-days, 'day')} late`} · ${d}`;
};
// a due date that needs attention stands out; the rest stay plain
export const dueTone = (days) => (days == null ? '' : days < 0 ? 'font-semibold text-red-700' : days <= 3 ? 'font-semibold text-gray-900' : 'text-gray-700');
export const when = (iso) => `${istDate(iso)} ${istTime(iso).slice(0, 5)}`;
export const btn = 'min-h-8 rounded-lg border border-gray-400 bg-white px-3 text-sm font-semibold text-gray-800 hover:bg-gray-50 disabled:opacity-50';
export function NextLink({ href, children }) {
  return <a href={href} className="no-print inline-flex min-h-10 items-center gap-2 rounded-lg bg-accent-800 px-3.5 text-sm font-semibold text-white hover:bg-accent-900">
    {children}<ArrowRight aria-hidden="true" className="h-4 w-4 shrink-0" />
  </a>;
}
export const col = (key, label, value = (r) => r[key], more = {}) => ({ key, label, value, ...more });
export const amount = (key, label, value = (r) => r[key]) => col(key, label, value, { right: true, render: (r) => money(value(r)) });
export const date = (key, label) => col(key, label, undefined, { render: (r) => <span className="whitespace-nowrap">{dmy(r[key])}</span> });
export const caseLink = (r) => r.case_id && <a className="font-semibold text-accent-700 underline" href={caseHref(r.case_id)}>Open case</a>;

export function useData(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const load = useCallback(() => (path ? call(path) : Promise.resolve(null)).then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message)), [path]);
  useEffect(() => { load(); }, [load]);
  return { data, error, setData, setError, load, loading: !data && !error, failed: !data && Boolean(error) };
}

// Two or three equal choices read as one segmented control; more become separate chips.
export function Chips({ options, value, onPick }) {
  const few = options.length <= 3;
  const look = (on) => (few ? `rounded-lg px-4 ${on ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-700'}`
    : `rounded-full border px-3 ${on ? 'border-accent-600 bg-accent-600 text-white' : 'border-gray-400 bg-white text-gray-800'}`);
  return (
    <div className={`no-print flex flex-wrap ${few ? 'w-fit gap-1 rounded-xl bg-gray-500/15 p-1' : 'gap-2'}`} role="group" aria-label="Show">
      {options.map(([k, label, count, title]) => (
        <button key={k} type="button" aria-pressed={value === k} onClick={() => onPick(k)} title={title} className={`min-h-9 text-sm font-semibold ${look(value === k)}`}>
          {label} <span className="tabular-nums">{count}</span>
        </button>
      ))}
    </div>
  );
}

// failed: the page's data never loaded, so show the error alone, not empty lists that say "nothing here"
export function Page({ title, sub, error, failed, retry, actions, children }) {
  return (
    <main className="animate-fade-in-up space-y-6 p-4 sm:px-8 sm:py-7">
      <PageHeader title={title} sub={sub}>{actions}</PageHeader>
      {error && (
        <p role="alert" className="flex flex-wrap items-center gap-3 rounded-lg bg-red-50 p-3 text-sm text-red-800">
          <span>{error}</span>
          {retry && <button type="button" onClick={retry} className="min-h-8 rounded-lg border border-red-300 bg-white px-3 font-semibold text-red-900">Try again</button>}
        </p>
      )}
      {!failed && children}
    </main>
  );
}

export const TABS = [['all', 'All'], ['matched', 'Matched'], ['partly', 'Partly matched'], ['amount_mismatch', 'Mismatch'], ['missing_in_2b', 'Missing in 2B'], ['missing_in_books', 'Missing in books'], ['duplicate_in_books', 'Entered twice']];
export const WHO = { missing_in_books: [Store, 'Shop'], missing_in_2b: [Truck, 'Supplier'], amount_mismatch: [Truck, 'Supplier'], duplicate_in_books: [Scale, 'CA'] };
export const TODO = { missing_in_books: 'Get the bill from the shop', missing_in_2b: 'Supplier has to report it', amount_mismatch: 'Supplier has to correct it', duplicate_in_books: 'Review duplicate' };

// the one next step for each result, said as a task
export const ACTION = { missing_in_books: 'Ask shop for bill', amount_mismatch: 'Review GST difference', missing_in_2b: 'Ask supplier to file', duplicate_in_books: 'Review duplicate' };

export const CHECK_RESULT = { pass: ['success', 'Pass'], fail: ['danger', 'Fail'], check: ['warning', 'Check'], cant_tell: ['neutral', "Can't tell"] };
export const orDash = (key, label, get = (r) => r[key]) => col(key, label, get, { right: true, render: (r) => (get(r) == null ? '–' : money(get(r))) });
