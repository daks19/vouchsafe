import { useState } from 'react';
import { call, post, clientPageHref } from '../../api';
import DataTable from '../../components/ui/DataTable';
import { Page, Chips, useData, col, money, btn } from '../shared';

const initial = (period) => ({ party: '', gstin: '', invoice_no: '', invoice_date: period ? `${period.slice(2)}-${period.slice(0,2)}-01` : '',
  doc_type: 'INV', taxable: '', rate: '0', igst: '0', cgst: '0', sgst: '0' });
const fields = [['party', 'Party name'], ['gstin', 'GSTIN'], ['invoice_no', 'Invoice number'], ['invoice_date', 'Invoice date', 'date'],
  ['taxable', 'Taxable value', 'number'], ['rate', 'GST rate (%)', 'number'], ['igst','IGST','number'], ['cgst','CGST','number'], ['sgst','SGST','number']];

export function Ledger() {
  const { data, error, failed, loading, load } = useData('/api/ledger');
  const settings = useData('/api/settings');
  const canEdit = settings.data && (!settings.data.role || settings.data.role === 'ca');
  const [tab, setTab] = useState('purchases');
  const [form, setForm] = useState(null), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const [voiding, setVoiding] = useState(null);
  const rows = data?.[tab] || [];
  const totals = data?.[tab === 'sales' ? 'sales_totals' : 'purchase_totals'];
  const save = async (e) => {
    e.preventDefault(); setBusy(true); setProblem('');
    try {
      const { id, version, ...values } = form;
      const body = Object.fromEntries([...fields.map(([key]) => [key, values[key]]), ['doc_type', values.doc_type]]);
      if (id) await call(`/api/ledger/sales/${encodeURIComponent(id)}`, { method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({...body, version}) });
      else await post(`/api/ledger/${tab}`, body);
      setForm(null); await load();
    } catch (e) { setProblem(e.message); } finally { setBusy(false); }
  };
  const remove = async () => {
    setBusy(true); setProblem('');
    try { await post(`/api/ledger/${tab}/${encodeURIComponent(voiding.id)}/void`, { version: voiding.version }); setVoiding(null); setForm(null); await load(); }
    catch (e) { setProblem(e.message); } finally { setBusy(false); }
  };
  return <Page title="Sales & purchase ledgers" sub="Recorded invoices and tax amounts. Sales do not feed a return or calculate tax payable." error={error} failed={failed} retry={load}>
    <div className="flex flex-wrap justify-between gap-3 items-center">
      <Chips options={ [['purchases','Purchases',data?.purchases.length], ['sales','Sales',data?.sales.length]] } value={tab} onPick={t => {setTab(t);setForm(null);setVoiding(null);setProblem('');}} />
      {canEdit && <button type="button" disabled={busy} className={btn} onClick={() => {setForm(initial(data?.period));setVoiding(null);setProblem('');}}>Add {tab === 'sales' ? 'sale' : 'purchase invoice'}</button>}
    </div>
    {totals && <div className="grid grid-cols-2 md:grid-cols-4 gap-3">{[['Documents', totals.count], ['Net taxable', money(totals.taxable)], ['Net recorded GST', money(totals.tax)], ['Net invoice value', money(totals.total)]].map(([label,value]) => <div key={label} className="card p-4"><p className="text-xs text-gray-600">{label}</p><p className="text-lg font-bold tabular-nums">{value}</p></div>)}</div>}
    {tab === 'purchases' && <p className="text-sm text-gray-600">Includes the uploaded register, read bills and manual invoices. Recorded amounts are not claimable ITC. Correct source-register rows through the existing upload workflow. <a className="text-accent-700 underline" href={clientPageHref('reconcile')}>Review reconciliation</a>.</p>}
    {problem && <p role="alert" className="text-sm text-red-800">{problem}</p>}
    {form && canEdit && <form onSubmit={save} className="card p-4 space-y-3">
      <h2 className="font-bold text-gray-900">{form.id ? 'Correct sale' : 'Record invoice'}</h2>
      <p className="text-sm text-gray-600">Copy the printed values from the document. The assistant does not invent tax figures.</p>
      <div className="grid gap-3 sm:grid-cols-3">{fields.map(([key,label,type]) => <label key={key} className="text-sm font-medium text-gray-700">{label}<input className="form-input-base w-full mt-1" type={type || 'text'} required={key !== 'gstin' || tab === 'purchases'} min={type === 'number' ? '0' : undefined} step={type === 'number' ? '0.01' : undefined} value={form[key]} onChange={e => setForm({...form,[key]:e.target.value})}/></label>)}
      <label className="text-sm font-medium">Document type<select className="form-input-base w-full mt-1" value={form.doc_type} onChange={e=>setForm({...form,doc_type:e.target.value})}><option value="INV">Invoice</option>{tab==='sales' && <><option value="CRN">Credit note</option><option value="DBN">Debit note</option></>}</select></label></div>
      {tab === 'purchases' && <p className="text-xs text-gray-600">Manual invoice intake runs the same reconciliation; it does not approve an IMS action.</p>}
      <div className="flex gap-2"><button type="submit" className={btn} disabled={busy}>{busy ? 'Saving…' : 'Save checked values'}</button><button type="button" disabled={busy} className={btn} onClick={()=>setForm(null)}>Cancel</button>{form.id && <button type="button" disabled={busy} className={btn} onClick={()=>setVoiding(form)}>Void sale</button>}</div>
    </form>}
    {tab==='purchases' && canEdit && rows.some(r=>r.manual_intake) && <details className="card p-3"><summary className="cursor-pointer font-semibold text-sm">Correct a manual purchase</summary><p className="text-xs text-gray-600 mt-2">Only a manual entry with no linked portal record or progressed case can be voided and re-entered. The history is retained.</p><ul className="space-y-2 mt-2">{rows.filter(r=>r.manual_intake).map(r=><li key={r.id} className="flex items-center gap-3 text-sm">{r.invoice_no} · {money(r.total)} <button type="button" className={btn} disabled={busy} onClick={()=>{setVoiding(r);setProblem('');}}>Review void</button></li>)}</ul></details>}
    {voiding && <div className="card p-4 space-y-2"><p className="font-semibold">Void {voiding.invoice_no}? The original remains in history.</p><button className={btn} disabled={busy} onClick={remove}>Confirm void</button> <button className={btn} disabled={busy} onClick={()=>setVoiding(null)}>Cancel</button></div>}
    <DataTable name={tab} rows={rows} loading={loading} search="Search party or invoice" empty={tab==='sales' ? 'No sales recorded. Add the first invoice.' : 'No purchase documents.'}
      onOpen={tab==='sales' && canEdit ? r=>{setForm({...r});setVoiding(null);setProblem('');} : undefined} openLabel="Edit"
      columns={[col('party','Party'), col('invoice_no','Invoice'),col('invoice_date','Date'),col('doc_type','Type'),col('taxable','Taxable',r=>r.taxable,{render:r=>money(r.taxable)}),col('tax','GST',r=>r.tax,{render:r=>money(r.tax)}),col('total','Total',r=>r.total,{render:r=>money(r.total)}),col('source','Source'), ...(tab==='purchases'?[col('match','Reconciliation')]:[])]}/>
    {data?.history.length>0 && <details className="card p-4"><summary className="cursor-pointer font-semibold">Ledger change history ({data.history.length})</summary><ul className="space-y-2 mt-3 text-sm">{[...data.history].reverse().map((x,i)=><li key={i} className="border-b border-gray-200 pb-2">{x.action} · {x.entry.invoice_no} · {money(x.entry.total)} · {x.by} <span className="text-gray-600">{x.at}</span></li>)}</ul></details>}
  </Page>;
}
