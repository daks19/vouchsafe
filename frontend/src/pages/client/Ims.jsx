import React, { useState } from 'react';
import { caseHref, post } from '../../api';
import DataTable from '../../components/ui/DataTable';
import SidePanel from '../../components/ui/SidePanel';
import Headline from '../../components/ui/Headline';
import { Chips, Page, amount, btn, col, date, money, plural, useData } from '../shared';

const IMS = { NO_ACTION: 'No action', ACCEPTED: 'Accept', REJECTED: 'Reject', PENDING: 'Pending' };

export function Ims() {
  const { data, error, failed, loading, setData, setError, load } = useData('/api/ims');
  const [open, setOpen] = useState(null);
  const [reason, setReason] = useState('');
  const [all, setAll] = useState(false);
  const rows = data?.rows ?? [];
  const flagged = rows.filter((r) => r.case_id || r.chosen || Number(r.reversal));
  const everything = all || !flagged.length;
  const ready = (data?.rows ?? []).filter((r) => r.queue === 'ready' || r.queue === 'failed').length;
  const send = async (path, body) => {
    try { setData(await post(path, body)); setError(null); setOpen(null); } catch (e) { setError(e.message); }
  };
  return (
    <Page title="IMS board" sub="Review an invoice, stage your choice, then save. The portal here is SIMULATED: nothing reaches the real GST portal." error={!open && error} failed={failed} retry={load}
          actions={<button type="button" disabled={!ready} className="min-h-10 rounded-lg bg-accent-600 px-4 text-sm font-semibold text-white disabled:opacity-50" onClick={() => send('/api/ims/push')}>{ready ? `Save ${plural(ready, 'change')} to simulated portal` : 'No changes to save'}</button>}>
      {data && rows.length > 0 && (
        <Headline eyebrow="Invoice Management System · simulated portal"
                  lead={flagged.length ? `${plural(flagged.length, 'invoice')} of ${rows.length} in IMS need${flagged.length === 1 ? 's' : ''} your review.` : `Nothing to choose: all ${plural(rows.length, 'invoice')} in IMS are as the books say.`}
                  figures={[{ label: 'Needs a look', value: flagged.length, tone: flagged.length ? 'warning' : undefined },
                    { label: 'Staged, not saved', value: ready, tone: ready ? 'warning' : undefined }]}
                  split={[['NO_ACTION', 'neutral'], ['ACCEPTED', 'success'], ['PENDING', 'warning'], ['REJECTED', 'danger']].map(([k, tone]) => (
                    { key: k, tone, label: `${IMS[k] === 'Accept' ? 'Accepted' : IMS[k] === 'Reject' ? 'Rejected' : IMS[k]} on the portal`, count: rows.filter((r) => r.action === k).length }))} />
      )}
      {flagged.length > 0 && <Chips value={all ? 'all' : 'look'} onPick={(k) => setAll(k === 'all')} options={[['look', 'Needs a look', flagged.length, 'Has an open case, a staged choice, or credit to reduce'], ['all', 'All', rows.length]]} />}
      <DataTable name="ims" loading={loading} rows={everything ? rows : flagged} empty="No invoices in IMS for this period." openLabel="Review invoice" onOpen={(r) => { setOpen(r); setReason(r.reason ?? ''); setError(null); }} columns={[
        col('trdnm', 'Supplier'), col('inum', 'Invoice'), col('doc_type', 'Type'), date('date', 'Date'), amount('tax', 'GST'),
        amount('reversal', 'ITC to reduce'), col('action', 'On the portal', (r) => IMS[r.action]),
        col('chosen', 'Staged choice', (r) => (r.chosen ? `${IMS[r.chosen]} · ${r.queue === 'ready' ? 'not saved yet' : r.queue === 'pushed' ? 'saved' : `save failed: ${r.error}`}` : ''))]} />
      {open && (
        <SidePanel title={`${open.trdnm} ${open.inum}`} onClose={() => setOpen(null)}>
          <p className="text-sm text-gray-700">GST {money(open.tax)} · now: {IMS[open.action]}</p>
          {open.case_id && (
            <dl className="mt-2 space-y-1 rounded-lg bg-gray-50 p-3 text-sm text-gray-800">
              {!open.locked && <div><dt className="inline font-semibold">Latest reply: </dt><dd className="inline">{open.last_reply ? `“${open.last_reply}”` : 'none yet'}</dd></div>}
              {open.recommendation && <div><dt className="inline font-semibold">Advice: </dt><dd className="inline">{open.recommendation}</dd></div>}
              <a className="font-semibold text-accent-700 underline" href={caseHref(open.case_id)}>Open the case</a>
            </dl>
          )}
          {open.locked ? <p className="mt-3 text-sm text-gray-700">A credit note is decided on its case, so the text you approve is the one saved, with the credit to reduce.</p> : <>
          <label className="mt-3 block text-sm font-semibold text-gray-800">Reason (needed for Reject and Pending)
            <input className="form-input-base mt-1 w-full" value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
          <p className="mt-3 text-sm text-gray-700">Picking one only stages it. Nothing is sent until you save.</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {Object.entries(IMS).map(([k, label]) => <button key={k} type="button" className={btn} onClick={() => send('/api/ims', { key: open.key, action: k, reason })}>{label}</button>)}
            {(open.queue === 'ready' || open.queue === 'failed') && <button type="button" className={btn} onClick={() => send('/api/ims/undo', { key: open.key })}>Undo the staged choice</button>}
          </div></>}
        </SidePanel>
      )}
    </Page>
  );
}
