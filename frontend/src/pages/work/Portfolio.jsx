import React, { useEffect, useState } from 'react';
import { getPortfolio } from '../../api';
import DataTable from '../../components/ui/DataTable';
import { useHash } from './Today';
import { setHashParam, splitHash } from '../../route';
import BarChart from '../../components/ui/BarChart';
import StatTile from '../../components/ui/StatTile';
import { WORKFLOW } from '../../status';
import { Page, col, dueIn, dueTone, plural } from '../shared';

// one task per client, not the same count three times
const next = (r) => (r.waiting?.you > 0 ? `Review ${plural(r.waiting.you, 'case')}` : r.priority === 'unopened' ? 'Open to count its cases'
  : r.waiting?.shop || r.waiting?.supplier ? 'Nothing for you yet' : 'Nothing open');
const others = (r) => [r.waiting?.shop && `Shop ${r.waiting.shop}`, r.waiting?.supplier && `${r.waiting.supplier === 1 ? 'Supplier' : 'Suppliers'} ${r.waiting.supplier}`].filter(Boolean).join(' · ');

const PRIORITY = {
  overdue: ['GSTR-3B past due, cases need you', 'fill-red-600'], this_week: ['Due within 7 days, cases need you', 'fill-amber-500'],
  needs_you: ['Cases need you', 'fill-amber-300'], waiting: ['Waiting on the shop or suppliers', 'fill-accent-400'],
  clear: ['Nothing open', 'fill-emerald-500'], unopened: ['Not opened yet', 'fill-gray-300'],
};

// A priority board: tiles, open cases per type, clients per priority (a bar filters the list). Every count is the server's.
export function Portfolio({ demo }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useHash();  // Back re-renders; picking a bar rewrites the address (setHashParam) and bumps tick
  const [, setTick] = useState(0);
  const asked = splitHash(window.location.hash).params.get('priority');
  const pick = PRIORITY[asked] || asked === 'need_you' ? asked : null;  // an unknown value shows every client
  const setPick = (k) => { setHashParam('priority', k ?? '', ''); setTick((n) => n + 1); };
  const load = () => getPortfolio().then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  const w = (k, label) => col(k, label, (r) => r.waiting?.[k], { hide: true });
  const t = data?.tiles;
  const rows = (data?.clients ?? []).filter((r) => !pick || (pick === 'need_you' ? r.waiting?.you > 0 : r.priority === pick));
  const showing = pick === 'need_you' ? 'Clients needing you' : PRIORITY[pick]?.[0];
  const opens = (k) => ({ pressed: pick === k, onClick: () => setPick(pick === k ? null : k) });
  return (
    <Page title="Portfolio" sub={`Every client, who its cases wait on, and the GSTR-3B date.${demo ? ' Fictional clients.' : ''}`} error={error} failed={!data && Boolean(error)} retry={load}>
      {t && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <StatTile value={t.clients} label="Clients" pressed={!pick} onClick={() => setPick(null)} />
          <StatTile value={t.need_you} label="Clients needing you" tone={t.need_you ? 'warning' : 'success'} {...opens('need_you')} />
          <StatTile value={t.overdue} label="GSTR-3B past due, cases open" tone={t.overdue ? 'danger' : 'success'} {...opens('overdue')} />
          <StatTile value={t.open_cases} label="Open cases" tone="accent" />
        </div>
      )}
      {t?.not_opened > 0 && <p className="text-sm text-gray-700">{t.not_opened} client{t.not_opened === 1 ? '' : 's'} not opened since the server started: open one to count its cases.</p>}
      {pick && <p className="text-sm text-gray-800">Showing: {showing}. <button type="button" className="font-semibold text-accent-700 underline" onClick={() => setPick(null)}>Show all clients</button></p>}
      <DataTable name="portfolio" loading={!data && !error} rows={rows} search="Search clients"
                 empty={pick ? <>No client matches this filter. <button type="button" className="font-semibold text-accent-700 underline" onClick={() => setPick(null)}>Show all clients</button></> : 'No clients yet.'} columns={[
        col('name', 'Client', undefined, { render: (r) => (r.link
          ? <a href={r.link} className="font-semibold text-accent-700 underline">{r.name}</a>
          : <span>{r.name}{r.sample && <span className="block text-xs font-normal text-gray-600">Sample, counted only</span>}</span>) }),
        col('next', 'Next action', next, { render: (r) => ((r.waiting?.you > 0 || r.priority === 'unopened') && r.link
          ? <a href={r.link} className="font-semibold text-accent-700 underline">{next(r)}</a>
          : <span className="text-gray-600">{next(r)}</span>) }),
        col('gstr3b_due', 'GSTR-3B due', undefined, { render: (r) => <span className={`whitespace-nowrap ${dueTone(r.days_left)}`}>{dueIn(r.days_left, r.gstr3b_due)}</span> }),
        col('others', 'Waiting on others', others, { render: (r) => <span className="text-gray-600">{others(r) || '–'}</span>, phone: false }),
        // the full counts stay in the CSV
        col('why', 'Why', undefined, { hide: true }), w('you', 'On you'), w('shop', 'On the shop'), w('supplier', 'On suppliers'),
        col('days_left', 'Days left', undefined, { hide: true })]} />
      {data && (
        <details className="card p-0" open={Boolean(pick)}>
          <summary className="flex min-h-11 cursor-pointer items-center px-4 font-bold text-gray-900">Charts: clients by priority, cases by type</summary>
          <div className="grid gap-3 p-4 pt-1 lg:grid-cols-2">
          <BarChart title="Clients by priority" sub="Pick a bar to list those clients." group="Priority" unit="clients"
                    rows={data.by_priority.map((b) => ({ key: b.key, label: PRIORITY[b.key][0], value: b.count, fill: PRIORITY[b.key][1] }))}
                    picked={pick} onPick={setPick} />
          <BarChart title="Open cases by type, all clients" sub="Cases not yet resolved or declined." group="Case type" unit="cases"
                    rows={data.by_type.map((b) => ({ key: b.key, label: WORKFLOW[b.key].label, value: b.count }))} />
          </div>
        </details>
      )}
    </Page>
  );
}
