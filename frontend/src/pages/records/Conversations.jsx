import { caseHref } from '../../api';
import DataTable from '../../components/ui/DataTable';
import Headline from '../../components/ui/Headline';
import { htmlLang } from '../../status';
import { Page, caseLink, col, plural, useData, when } from '../shared';

const invoiceOf = (cid) => (cid.includes('|') ? cid.split('|')[1] : null);

// One case's messages as the phone shows them: what Vouchsafe sent on the right, what the person said on the left.
function Thread({ id, list }) {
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
              {m.direction === 'sent' ? 'Sent after approval' : `${m.person.split(' (')[0]} replied`} · {when(m.at)}
            </p>
          </li>
        ))}
      </ol>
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
  const all = data?.messages ?? [];
  const by = new Map();  // the list is newest first, so the newest thread comes first
  for (const m of all) by.set(m.case_id, [...(by.get(m.case_id) ?? []), m]);
  // inside a thread, oldest first; a stable sort keeps a question before a reply logged in the same second
  const threads = [...by].map(([id, list]) => [id, list.sort((a, c) => (a.at < c.at ? -1 : a.at > c.at ? 1 : 0))]);
  const replies = all.filter((m) => m.direction === 'reply').length;
  const languages = [...new Set(all.map((m) => m.language))];
  return (
    <Page title="Conversations" sub="Every message sent and reply heard, across cases." error={error} failed={failed} retry={load}>
      {all.length > 0 && (
        <Headline eyebrow="Messages and replies, one conversation per case"
                  lead={`${plural(threads.length, 'conversation')}, in ${languages.join(', ')}. Nothing went out without a person approving it.`}
                  figures={[{ label: 'Sent', value: all.length - replies }, { label: 'Replies heard', value: replies, tone: replies ? 'success' : undefined }]} />
      )}
      {threads.length > 0 && <div className="grid items-start gap-4 lg:grid-cols-2">{threads.map(([id, list]) => <Thread key={id} id={id} list={list} />)}</div>}
      <Fold folded={all.length > 0}>
        <DataTable name="conversations" loading={loading} rows={all} empty="No messages yet. Approve a question on a case; it and every reply show here." emptyAction={{ label: 'Open the CA\'s day', href: '#today' }}
                   columns={[col('at', 'When', undefined, { render: (r) => when(r.at) }), col('person', 'Person'), col('language', 'Language'), col('direction', 'Direction'),
                     col('text', 'Message', undefined, { render: (r) => <span lang={r.lang ? htmlLang(r.lang) : undefined}>{r.text} {caseLink(r)}</span> })]} />
      </Fold>
    </Page>
  );
}
