import React, { useState } from 'react';
import { CheckCircle2, FileUp } from 'lucide-react';
import { addClient, reportCancelled, uploadClientFile } from '../../api';
import { LANGUAGE } from '../../status';

const button = 'inline-flex items-center gap-1.5 rounded-lg bg-accent-600 px-4 py-2 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-50';
const SCHEMES = { regular_monthly: 'Regular, monthly returns', regular_qrmp: 'Regular, quarterly returns (QRMP)' };

// Last month as yyyy-mm: the usual return to check.
const lastMonth = () => { const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() - 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };

// A new client: their business details. Their files are uploaded on the next screen.
export function AddClient({ demo = false, onAdded, onCancel }) {
  const [f, setF] = useState({ trade_name: '', gstin: '', month: lastMonth(), language: '', receiver: '', scheme: 'regular_monthly' });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const [yyyy, mm] = f.month.split('-');  // <input type="month"> gives yyyy-mm; the GST portal says MMYYYY
      const { month, ...rest } = f;
      onAdded(await addClient({ ...rest, gstin: f.gstin.trim().toUpperCase(), period: `${mm}${yyyy}` }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const label = 'block text-sm font-semibold text-gray-700';
  return (
    <main className="px-6 py-8 flex justify-center animate-fade-in-up">
      <form className="card w-full max-w-lg p-6 space-y-4" onSubmit={submit}>
        <h2 className="text-xl font-display font-bold text-gray-900">Add a client</h2>
        {demo && <p className="text-sm text-gray-700">Use fictional details and files only. This practice is temporary. Approved messages may reach the demo phone.</p>}
        <label className={label}>Business name
          <input className="form-input-base mt-1 w-full" required value={f.trade_name} onChange={set('trade_name')} />
        </label>
        <label className={label}>GSTIN
          <input className="form-input-base mt-1 w-full font-mono uppercase" required maxLength={15} value={f.gstin} onChange={set('gstin')} />
          {/^\d{2}[A-Za-z0-9]{13}$/.test(f.gstin.trim()) && <span className="mt-1 block text-xs font-normal text-gray-600">State code: {f.gstin.trim().slice(0, 2)} (read from the GSTIN)</span>}
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className={label}>GSTR-2B month to check (last month unless you change it)
            <input className="form-input-base mt-1 w-full" type="month" required value={f.month} onChange={set('month')} />
          </label>
          <label className={label}>Filing type
            <select className="form-input-base mt-1 w-full" value={f.scheme} onChange={set('scheme')}>
              {Object.entries(SCHEMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
        </div>
        <label className={label}>Who receives goods at the shop
          <input className="form-input-base mt-1 w-full" required placeholder="e.g. Ravi (store keeper)" value={f.receiver} onChange={set('receiver')} />
        </label>
        <label className={label}>Language they speak
          <select className="form-input-base mt-1 w-full" required value={f.language} onChange={set('language')}>
            <option value="" disabled>Pick their language</option>
            {Object.entries(LANGUAGE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <div className="flex gap-2">
          <button type="submit" className={button} disabled={busy}>{busy ? 'Working…' : 'Add client'}</button>
          <button type="button" className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50" onClick={onCancel}>Cancel</button>
        </div>
      </form>
    </main>
  );
}

// What a file would load, shown before anything changes; "Use this file" only for a clean file.
function Preview({ kind, p, file, busy, onUse, onCancel }) {
  const rupee = (s) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(s);
  return (
    <div className={`rounded-lg border p-3 text-sm space-y-2 ${p.ok ? 'border-emerald-300 bg-emerald-50' : 'border-red-300 bg-red-50'}`} role="status">
      <p className="font-semibold text-gray-900">{file.name}</p>
      {kind === 'gstr2b' && p.ok && <p className="text-gray-800">GSTR-2B for {p.period.slice(0, 2)}-{p.period.slice(2)}{p.later && ' (a later month: bills reported late)'}: {p.invoices} invoices from {p.suppliers} suppliers, GST {rupee(p.gst)}.</p>}
      {kind === 'books' && p.accepted != null && <p className="text-gray-800"><b>{p.accepted}</b> bills read cleanly{p.skipped.length > 0 && <>; <b className="text-red-800">{p.skipped.length + p.more}</b> rows have a problem</>}.</p>}
      {p.error && <p className="text-red-800"><b>First problem:</b> {p.error}</p>}
      {p.skipped?.length > 1 && <ul className="list-disc pl-5 text-xs text-red-800">{p.skipped.slice(1).map((x) => <li key={x}>{x}</li>)}{p.more > 0 && <li>and {p.more} more</li>}</ul>}
      {p.fix && <p className="text-gray-800"><b>Fix:</b> {p.fix}</p>}
      {p.sample?.length > 0 && p.ok && (
        <table className="w-full text-xs"><thead><tr className="text-left text-gray-600"><th>Supplier</th><th>Invoice</th><th>Date</th><th className="text-right">Taxable</th></tr></thead>
          <tbody>{p.sample.map((r, i) => <tr key={i}><td>{r.supplier_name}</td><td>{r.invoice_no}</td><td>{r.invoice_date}</td><td className="text-right">{rupee(r.taxable_value)}</td></tr>)}</tbody></table>)}
      {p.ok && p.replaces && <p className="font-semibold text-amber-900">This replaces the file uploaded before. Each case keeps its history.</p>}
      <div className="flex gap-2">
        {p.ok && <button type="button" className={button} disabled={busy} onClick={onUse}>{busy ? 'Working…' : 'Use this file'}</button>}
        <button type="button" className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50" onClick={onCancel}>{p.ok ? 'Cancel' : 'Choose another file'}</button>
      </div>
    </div>
  );
}

function Upload({ client, step, kind, title, hint, accept, done, onUploaded }) {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [seen, setSeen] = useState(null);  // { file, p }: the preview of the file chosen; nothing is written yet
  const pick = async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      setSeen({ file, p: await uploadClientFile(client.id, kind, file, true) });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  const use = async () => {
    setBusy(true);
    setError(null);
    try {
      onUploaded(await uploadClientFile(client.id, kind, seen.file));
      setSeen(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="rounded-xl border border-gray-200 p-4 space-y-2">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-gray-600">Step {step} of 3</p>
          <p className="font-semibold text-gray-900">{title}</p>
          <p className="text-sm text-gray-600">{hint}</p>
        </div>
        {done && <span className="inline-flex items-center gap-1 text-sm font-semibold text-emerald-700"><CheckCircle2 className="w-4 h-4" />Uploaded</span>}
      </div>
      {seen ? <Preview kind={kind} p={seen.p} file={seen.file} busy={busy} onUse={use} onCancel={() => setSeen(null)} /> : (
        <label className={`${button} cursor-pointer`}>
          <FileUp className="w-4 h-4" />{busy ? 'Checking…' : done ? 'Upload a new file' : 'Choose file'}
          <input type="file" accept={accept} className="sr-only" disabled={busy} onChange={pick} />
        </label>)}
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    </div>
  );
}

// A supplier the GST portal shows as cancelled from a past date: Vouchsafe opens a W3 case to keep the evidence.
function CancelledSupplier({ client, onChanged }) {
  const [f, setF] = useState({ gstin: '', effective_from: '' });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onChanged(await reportCancelled(client.id, { gstin: f.gstin.trim().toUpperCase(), effective_from: f.effective_from }));
      setF({ gstin: '', effective_from: '' });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  const dd = (iso) => iso.split('-').reverse().join('-');
  return (
    <form className="rounded-xl border border-gray-200 p-4 space-y-2" onSubmit={submit}>
      <p className="font-semibold text-gray-900">A supplier's registration was cancelled</p>
      <p className="text-sm text-gray-600">If the GST portal shows a supplier's registration cancelled from a past date, enter it here. Vouchsafe opens a case for that supplier's bills from that date and lists the proof to keep.</p>
      {client.cancelled?.length > 0 && (
        <ul className="text-sm text-gray-700 list-disc pl-5">
          {client.cancelled.map((c) => <li key={c.gstin}><span className="font-mono">{c.gstin}</span>, cancelled from {dd(c.effective_from)}</li>)}
        </ul>
      )}
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="block text-sm font-semibold text-gray-700">Supplier's GSTIN
          <input className="form-input-base mt-1 w-full font-mono uppercase" required maxLength={15} value={f.gstin}
                 onChange={(e) => setF({ ...f, gstin: e.target.value })} />
        </label>
        <label className="block text-sm font-semibold text-gray-700">Cancelled from
          <input className="form-input-base mt-1 w-full" type="date" required value={f.effective_from}
                 onChange={(e) => setF({ ...f, effective_from: e.target.value })} />
        </label>
      </div>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <button type="submit" className={button} disabled={busy}>{busy ? 'Working…' : 'Report it'}</button>
    </form>
  );
}

// A client's two files. Once both are in, Vouchsafe matches them and opens the cases.
export function ClientFiles({ client, onChanged, onOpen }) {
  const mm = client.period ? `${client.period.slice(0, 2)}-${client.period.slice(2)}` : '';
  return (
    <main className="px-6 py-8 flex justify-center animate-fade-in-up">
      <div className="card w-full max-w-lg p-6 space-y-4">
        <h2 className="text-xl font-display font-bold text-gray-900">{client.name}: files for {mm}</h2>
        <p className="text-sm text-gray-600">Vouchsafe matches the purchase register against GSTR-2B and opens a case for every bill that doesn't agree. Uploading a file again keeps each case's history: a case the new file settles is marked so, and new mismatches open. Once this month's GSTR-2B is in, you can also upload a later month's: bills the suppliers reported late are found there.</p>
        <Upload client={client} step={1} kind="gstr2b" title="GSTR-2B (JSON)" accept=".json,application/json" done={client.files.gstr2b}
                hint={`From the GST portal: Returns › GSTR-2B › ${mm} › Download JSON.`} onUploaded={onChanged} />
        <Upload client={client} step={2} kind="books" title="Purchase register (CSV)" accept=".csv,text/csv" done={client.files.books}
                hint="Columns: supplier_gstin, supplier_name, invoice_no, invoice_date (dd-mm-yyyy), taxable_value, rate, igst, cgst, sgst, and optionally doc_type (INV, CRN, DBN) and supplier_filing (monthly or quarterly). A bill on several rows, one per rate, is read as one bill."
                onUploaded={onChanged} />
        <div className="rounded-xl border border-dashed border-gray-300 p-4">
          <p className="text-xs font-semibold text-gray-600">Step 3 of 3 · optional</p>
          <p className="font-semibold text-gray-900">Bill photos</p>
          <p className="text-sm text-gray-600">{client.ready ? 'Add them on the Cases page: each photo is read and matched at once.' : 'After steps 1 and 2, add the shop\'s bill photos on the Cases page. You can skip this.'}</p>
        </div>
        {client.ready && <CancelledSupplier client={client} onChanged={onChanged} />}
        {client.ready && <button type="button" className={button} onClick={onOpen}>Open the cases</button>}
      </div>
    </main>
  );
}
