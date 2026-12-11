import React, { useEffect, useState } from 'react';
import { CheckCircle2, Copy, Send } from 'lucide-react';
import { getPeople, unlinkPerson } from '../../api';

// Who Vouchsafe may message for this client. Each person taps their own link once; after that, approved
// questions go to their Telegram and their answers come back to the right case. Nobody else gets anything.
export default function People({ client, as: Tag = 'main' }) {  // inside another page: as="section"
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [copied, setCopied] = useState(null);
  useEffect(() => {
    const load = () => getPeople(client.id).then(setData).catch((e) => setError(e.message));
    load();
    const t = setInterval(load, 4000);  // shows "Linked" as soon as someone taps their link
    return () => clearInterval(t);
  }, [client.id]);

  const copy = async (p) => {
    try { await navigator.clipboard.writeText(p.link); setCopied(p.person); } catch { setCopied(null); }
  };

  return (
    <Tag className="px-6 py-8 flex justify-center animate-fade-in-up">
      <div className="card w-full max-w-2xl p-6 space-y-4">
        <h2 className="text-xl font-display font-bold text-gray-900">{client.name}: people to ask</h2>
        <p className="text-sm text-gray-600">Send each person their link (by SMS or WhatsApp). They tap it and press Start in Telegram, once. A link works for 48 hours.
          Questions then reach them in their language, and they answer by typing or by voice. A message to someone who hasn't linked is not sent.</p>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        {data && !data.telegram && (
          <p className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900">Telegram isn't switched on for this server, so there are no links yet. Start it with <code>--channel telegram</code>.</p>
        )}
        <ul className="divide-y divide-gray-100">
          {data?.people.map((p) => (
            <li key={p.person} className="py-3 flex flex-wrap items-center gap-3">
              <div className="flex-1 min-w-[12rem]">
                <p className="font-semibold text-gray-900">{p.label}</p>
                <p className="text-sm text-gray-600">{p.role}</p>
              </div>
              {p.linked ? (
                <span className="flex items-center gap-3">
                  <span className="inline-flex items-center gap-1 text-sm font-semibold text-emerald-700"><CheckCircle2 className="w-4 h-4" />Linked</span>
                  <button type="button" className="text-sm font-semibold text-gray-600 underline hover:text-gray-900"
                          onClick={() => window.confirm(`Stop sending ${p.label}'s messages to this chat?`)
                            && unlinkPerson(client.id, p.person).then(() => getPeople(client.id).then(setData)).catch((e) => setError(e.message))}>Unlink</button>
                </span>
              ) : p.link ? (
                <span className="flex items-center gap-2">
                  <button type="button" onClick={() => copy(p)}
                          className="inline-flex whitespace-nowrap items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-semibold text-gray-700 hover:bg-gray-50">
                    <Copy className="w-4 h-4" />{copied === p.person ? 'Copied' : 'Copy link'}
                  </button>
                  <a href={p.link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-semibold text-accent-700 underline"><Send className="w-4 h-4" />Open</a>
                </span>
              ) : <span className="text-sm text-gray-500">Not linked</span>}
            </li>
          ))}
        </ul>
      </div>
    </Tag>
  );
}
