import React, { useState } from 'react';
import { caseHref, post } from '../../api';
import DataTable from '../../components/ui/DataTable';
import { historyLine } from '../../components/case/caseWords';
import { useHash } from '../work/Today';
import { splitHash } from '../../route';
import { tamperedCopy } from '../../audit/tamper';
import Headline from '../../components/ui/Headline';
import { Page, btn, col, plural, useData, when } from '../shared';

const WHO_DID = { owner: 'Owner', CA: 'CA', ca: 'CA', ims: 'CA', shop: 'Shop', bill: 'Shop', supplier: 'Supplier' };
// a question sent and a hand-over are Vouchsafe's own steps, whoever they are addressed to
const whoOf = (r) => (['shop.asked', 'supplier.messaged', 'ca.handoff'].includes(r.kind) ? 'Vouchsafe' : WHO_DID[r.kind.split('.')[0]] ?? 'Vouchsafe');
const invoiceOf = (r) => (r.case_id?.includes('|') ? r.case_id.split('|')[1] : /\b[A-Z]{2,4}\/\d+\b/.exec(r.summary)?.[0] ?? '');
export function Audit() {
  const { data, error, failed, loading, load } = useData('/api/audit');
  const [said, setSaid] = useState('');
  const [who, setWho] = useState('All');
  useHash();
  const asked = splitHash(window.location.hash).params.get('case');  // from a case's "See it in the audit trail"
  const rows = (data?.events ?? []).filter((r) => (!asked || r.case_id === asked) && (who === 'All' || whoOf(r) === who));
  const check = async (file) => {
    try {
      const copy = JSON.parse(await file.text());
      const r = await post('/api/audit/verify', { events: copy.events, fingerprint: copy.fingerprint });
      setSaid(r.ok ? 'The copy agrees with its fingerprint.' : `Changed: it stops agreeing at event ${r.first_bad + 1}.`);
    } catch (e) { setSaid(`Could not check that file: ${e.message}`); }
  };
  // a visitor's check: the copy as exported (agrees), then the same copy with one figure changed by 1 (stops agreeing)
  const verifyOwn = async (tamper) => {
    const t = tamper ? tamperedCopy(data) : { copy: data };
    const r = await post('/api/audit/verify', { events: t.copy.events, fingerprint: t.copy.fingerprint });
    setSaid(!tamper ? (r.ok ? 'The untouched copy agrees with its fingerprint.' : 'The untouched copy does not agree.')
      : r.ok ? 'The changed copy still agrees: the check is not working.'
        : `${t.from ? `Changed ${t.from} to ${t.to} in event ${t.index + 1}. ` : `Changed one character in event ${t.index + 1}. `}The copy stops agreeing at event ${r.first_bad + 1}.`);
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' }));
    Object.assign(document.createElement('a'), { href: url, download: 'audit-trail.json' }).click();
    URL.revokeObjectURL(url);
  };
  return (
    <Page title="Audit trail" sub="Every event, each carrying the fingerprint of the one before. Verifying a copy shows the history was not edited since it was exported; it does not show that a figure is right." error={error} failed={failed} retry={load}
          actions={<>
            <button type="button" className={btn} disabled={!data?.events?.length} onClick={() => verifyOwn(false)}>Check the untouched copy</button>
            <button type="button" className={btn} disabled={!data?.events?.length} onClick={() => verifyOwn(true)}>Change one rupee in a copy and check it</button>
            <button type="button" className={btn} disabled={!data} onClick={download}>Download</button>
            <label className={`${btn} inline-flex cursor-pointer items-center focus-within:outline-2`}>Verify a copy<input type="file" accept="application/json" className="sr-only" onChange={(e) => e.target.files[0] && check(e.target.files[0])} /></label>
          </>}>
      {data && data.events.length > 0 && (
        <Headline eyebrow="Audit trail · this client, this month"
                  lead={`${plural(data.events.length, 'event')}, each chained to the one before. Who did what:`}
                  split={[['Vouchsafe', 'info'], ['Owner', 'success'], ['CA', 'neutral'], ['Shop', 'warning'], ['Supplier', 'danger']].map(([w, tone]) => (
                    { key: w, tone, label: w, count: data.events.filter((e) => whoOf(e) === w).length }))} />
      )}
      <p role="status" className="text-sm font-semibold text-gray-900">{said}</p>
      {data && <p className="text-xs text-gray-600">Fingerprint: <span className="break-all font-mono">{data.fingerprint}</span></p>}
      {asked && <p className="flex flex-wrap gap-x-4 text-base text-gray-900"><b>Invoice {invoiceOf({ case_id: asked, summary: '' }) || '(supplier case)'}</b>
        <a className="font-semibold text-accent-700 underline" href={caseHref(asked)}>Back to the case</a><a className="font-semibold text-accent-700 underline" href="#audit">Show every case</a></p>}
      <div role="group" aria-label="Who" className="no-print flex flex-wrap gap-2">
        {['All', ...Object.values(WHO_DID).filter((v, i, a) => a.indexOf(v) === i)].map((w) => (
          <button key={w} type="button" aria-pressed={who === w} onClick={() => setWho(w)}
                  className={`min-h-8 rounded-full border px-3 text-sm font-semibold ${who === w ? 'border-accent-600 bg-accent-600 text-white' : 'border-gray-400 bg-white text-gray-800'}`}>{w}</button>
        ))}
      </div>
      <DataTable name="audit" loading={loading} rows={rows}
                 empty={who === 'All' ? 'Nothing recorded yet.' : <>No events by {who} for this client this month.
                   <button type="button" onClick={() => setWho('All')} className="font-semibold text-accent-700 underline">Clear the filter</button></>}
                 columns={[
        col('at', 'When', undefined, { render: (r) => <span className="whitespace-nowrap">{when(r.at)}</span> }), col('who', 'Who', whoOf), col('kind', 'Action', (r) => historyLine(r) ?? r.summary),
        col('invoice', 'Invoice', invoiceOf, { render: (r) => (/^W\d:/.test(r.case_id ?? '') ? <a className="font-semibold text-accent-700 underline" href={caseHref(r.case_id)}>{invoiceOf(r) || r.case_id}</a> : (r.case_id ?? '')) }),
        col('summary', 'Reason', (r) => r.summary),
        col('hash', 'Fingerprint', (r) => r.hash, { render: (r) => <details><summary className="cursor-pointer text-xs font-semibold text-accent-700">Show</summary>
          <p className="mt-1 break-all font-mono text-xs">{r.hash}</p><p className="text-xs text-gray-600">after <span className="break-all font-mono">{r.prev.slice(0, 12)}…</span></p></details> })]} />
    </Page>
  );
}
