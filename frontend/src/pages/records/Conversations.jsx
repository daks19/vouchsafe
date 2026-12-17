import { useEffect, useState } from 'react';
import { Mic, Square } from 'lucide-react';
import useVoiceInput from '../../hooks/useVoiceInput';
import { caseHref, caseAction, post } from '../../api';
import DataTable from '../../components/ui/DataTable';
import Headline from '../../components/ui/Headline';
import { htmlLang } from '../../status';
import { Page, btn, caseLink, col, plural, useData, when } from '../shared';

const invoiceOf = (cid) => (cid.includes('|') ? cid.split('|')[1] : null);

// One case's messages as the phone shows them: what Vouchsafe sent on the right, what the person said on the left.
function Composer({ lang, submit, label }) {
  const [text, setText] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const voice = useVoiceInput({ lang, onText:setText });
  const capturing = voice.phase !== 'idle';
  return <form className="space-y-2" onSubmit={async e=>{
    e.preventDefault(); if (!text.trim() || capturing || busy) return;
    setBusy(true); setError('');
    try { await submit(text); setText(''); } catch(e) {setError(e.message);} finally {setBusy(false);}
  }}>
    <div className="flex gap-2"><input className="form-input-base min-w-0 flex-1" aria-label={label} value={text} maxLength={500} onChange={e=>setText(e.target.value)} placeholder={label}/>
      {voice.available && <button type="button" className={btn} disabled={busy} aria-label={capturing?'Stop dictation':'Dictate reply'} onClick={voice.toggle}>{capturing?<Square className="h-4 w-4"/>:<Mic className="h-4 w-4"/>}</button>}
      <button type="submit" className={btn} disabled={busy || capturing || !text.trim()}>{busy?'Working…':label.startsWith('Record')?'Record':'Preview'}</button></div>
    {voice.note && <p role="status" className="text-xs text-gray-600">{voice.note}</p>}{error && <p role="alert" className="text-sm text-red-800">{error}</p>}
  </form>;
}

function PhoneThread({ person, list, refresh, canReply }) {
  const [draft,setDraft] = useState(null), [busy,setBusy] = useState(false), [error,setError] = useState('');
  return <article className="card p-4 space-y-3">
    <h2 className="font-bold">{list[0].label}</h2><p className="text-xs text-gray-600">General phone messages · not invoice evidence</p>
    <ol className="flex flex-col gap-2">{list.map(m=><li key={m.id} className={`max-w-[85%] rounded-xl px-3 py-2 text-sm ${m.direction==='sent'?'bg-accent-100 self-end':'bg-gray-100 self-start'}`}><p className="whitespace-pre-wrap break-words">{m.text}</p><p className="text-xs text-gray-600">{m.source} · {when(m.at)}{m.approved_by?' · '+m.approved_by:''}</p></li>)}</ol>
    {canReply && !draft && <Composer label="Reply to linked phone" lang="en-IN" submit={async text=>setDraft(await post('/api/conversations/draft',{person,text}))}/>}
    {draft && <div className="rounded-lg border border-accent-300 p-3 space-y-2"><p className="font-semibold text-sm">Approve exact text to {draft.label}</p><p className="text-sm whitespace-pre-wrap">{draft.text}</p><button className={btn} disabled={busy} onClick={async()=>{setBusy(true);setError('');try{await post('/api/conversations/send',{token:draft.token});setDraft(null);await refresh();}catch(e){setError(e.message);setDraft(null);}finally{setBusy(false);}}}>Approve and send</button> <button className={btn} disabled={busy} onClick={()=>setDraft(null)}>Cancel</button></div>}
    {error && <p role="alert" className="text-sm text-red-800">{error}</p>}
  </article>;
}

function Thread({ id, list, waiting, run, refresh, canEdit }) {
  const first = list[0];
  return (
    <article className="card flex flex-col p-0" aria-label={`${first.person}${invoiceOf(id) ? `, invoice ${invoiceOf(id)}` : ''}`}>
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b border-gray-200 px-4 py-2.5">
        <h2 className="min-w-0 font-bold text-gray-900">{first.person}</h2>
        <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs font-semibold text-gray-700">{first.language}</span>
        <a className="ml-auto text-sm font-semibold text-accent-700 underline" href={caseHref(id)}>{invoiceOf(id) ? `Invoice ${invoiceOf(id)}` : 'Open case'}</a>
      </header>
      <ol className="flex flex-col gap-2 p-4">
        {list.map((m, i) => (
          <li key={i} className={`max-w-[85%] ${m.direction === 'sent' ? 'self-end' : 'self-start'}`}>
            <p lang={m.lang ? htmlLang(m.lang) : undefined}
               className={`whitespace-pre-line rounded-2xl px-3.5 py-2 text-sm leading-relaxed text-gray-900 ${m.direction === 'sent' ? 'rounded-br-md bg-accent-100' : 'rounded-bl-md border border-gray-200 bg-white'}`}>{m.text}</p>
            <p className={`mt-0.5 text-xs text-gray-600 ${m.direction === 'sent' ? 'text-right' : ''}`}>
              {m.direction === 'sent' ? 'Sent after approval' : `${m.person.split(' (')[0]} replied`} {m.voice ? '· voice' : ''} · {when(m.at)}
            </p>
          </li>
        ))}
      </ol>
      {waiting && canEdit && <div className="border-t border-gray-200 p-3"><p className="text-xs text-gray-600 mb-2">Record what the receiver actually said. This is not a phone message or proof of delivery.</p><Composer label="Record a shop reply" lang={first.lang} submit={async text=>{await caseAction(id,'reply',{text,run});await refresh();}}/></div>}
    </article>
  );
}

// With messages the table folds under the threads; with none it is the page's empty state.
const Fold = ({ folded, children }) => (folded ? (
  <details>
    <summary className="no-print min-h-11 cursor-pointer content-center text-sm font-semibold text-accent-700 underline">Every message as a table (CSV, print)</summary>
    {children}
  </details>
) : children);

export function Conversations() {
  const { data, error, failed, loading, load } = useData('/api/conversations');
  const settings = useData('/api/settings');
  const canEdit = settings.data && (!settings.data.role || settings.data.role === 'ca');
  const [search,setSearch] = useState('');
  useEffect(()=>{const timer = setInterval(()=>{if (!document.hidden) load();},5000); return ()=>clearInterval(timer);},[load]);
  const inbox = data?.inbox ?? [];
  const phone = new Map();
  for (const m of inbox) phone.set(m.person, [...(phone.get(m.person)||[]),m]);
  const q = search.trim().toLowerCase();
  const matches = (list) => !q || list.some(m=>[m.person,m.label,m.text,m.case_id].some(x=>String(x||'').toLowerCase().includes(q)));
  const all = data?.messages ?? [];
  const by = new Map();  // the list is newest first, so the newest thread comes first
  for (const m of all) by.set(m.case_id, [...(by.get(m.case_id) ?? []), m]);
  // inside a thread, oldest first; a stable sort keeps a question before a reply logged in the same second
  const threads = [...by].map(([id, list]) => [id, list.sort((a, c) => (a.at < c.at ? -1 : a.at > c.at ? 1 : 0))]);
  const replies = all.filter((m) => m.direction === 'reply').length;
  const languages = [...new Set(all.map((m) => m.language))];
  return (
    <Page title="Conversations" sub="Case conversations and linked phone inbox. Refreshes every five seconds." error={error} failed={failed} retry={load}>
      {all.length > 0 && (
        <Headline eyebrow="Messages and replies, one conversation per case"
                  lead={`${plural(threads.length, 'conversation')}, in ${languages.join(', ')}. Nothing went out without a person approving it.`}
                  figures={[{ label: 'Sent', value: all.length - replies }, { label: 'Replies heard', value: replies, tone: replies ? 'success' : undefined }]} />
      )}
      <div className="flex gap-2"><input className="form-input-base flex-1 max-w-md" aria-label="Search conversations" placeholder="Search person, invoice or message" value={search} onChange={e=>setSearch(e.target.value)}/><button className={btn} onClick={load}>Refresh</button></div>
      {data?.demo && canEdit && <details className="card p-3"><summary className="cursor-pointer text-sm font-semibold">Rehearse an incoming phone message (simulated)</summary><div className="mt-3"><Composer lang="en-IN" label="Record simulated message" submit={async text=>{await post('/api/conversations/demo-message',{person:'receiver',text});await load();}}/></div></details>}
      <div className="grid gap-4 xl:grid-cols-2">
        <section className="space-y-3"><h2 className="font-bold">Case conversations</h2>{threads.filter(([,list])=>matches(list)).map(([id,list])=><Thread key={id} id={id} list={list} waiting={data?.waiting?.includes(id)} run={data?.run} refresh={load} canEdit={canEdit}/>)}</section>
        <section className="space-y-3"><h2 className="font-bold">Phone inbox</h2>{phone.size===0 && <p className="card p-4 text-sm text-gray-600">No unassigned messages from linked phones yet. Case replies appear on the left.</p>}{[...phone].filter(([,list])=>matches(list)).map(([person,list])=><PhoneThread key={person} person={person} list={[...list].reverse()} refresh={load} canReply={canEdit && data?.can_reply}/>)}</section>
      </div>
      <Fold folded={all.length > 0}>
        <DataTable name="conversations" loading={loading} rows={all} empty="No messages yet. Approve a question on a case; it and every reply show here." emptyAction={{ label: 'Open the CA\'s day', href: '#today' }}
                   columns={[col('at', 'When', undefined, { render: (r) => when(r.at) }), col('person', 'Person'), col('language', 'Language'), col('direction', 'Direction'),
                     col('text', 'Message', undefined, { render: (r) => <span lang={r.lang ? htmlLang(r.lang) : undefined}>{r.text} {caseLink(r)}</span> })]} />
      </Fold>
    </Page>
  );
}
