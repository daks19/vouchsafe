import React, { useEffect, useState } from 'react';
import { getTeam, post, removeMember } from '../../api';

// Settings → Team: who works with this CA. An assistant works every client but cannot approve what goes out;
// an owner sees their own client, read-only. Access is by the email the person signs in with.
const ROLE = { assistant: 'Assistant: works every client, cannot approve', owner: 'Owner: sees one client, read-only' };

export default function Team({ sample = false }) {
  const [t, setT] = useState(null);
  const [error, setError] = useState(null);
  const [v, setV] = useState({ email: '', role: 'assistant', client_id: '' });
  const act = async (p) => { try { setT(await p); setError(null); } catch (e) { setError(e.message); } };
  useEffect(() => { getTeam().then(setT).catch(() => setT(null)); }, []);
  if (!t) return null;  // the offline demo has no accounts
  const add = (e) => {
    e.preventDefault();
    act(post('/api/team', { ...v, client_id: v.role === 'owner' ? Number(v.client_id) : null }).then((x) => { setV({ email: '', role: 'assistant', client_id: '' }); return x; }));
  };
  const actAs = async (role) => { try { await post('/api/demo/as', { role }); window.location.reload(); } catch (e) { setError(e.message); } };
  return (
    <section className="card space-y-3 p-4" aria-labelledby="set-team">
      <h2 id="set-team" className="font-bold text-gray-900">Team</h2>
      <p className="text-sm text-gray-700">Only the CA approves a message, a hand-off or an IMS action. The history names who did each step.</p>
      {t.members.length === 0 ? <p className="text-sm text-gray-700">Just you so far.</p> : (
        <ul className="divide-y divide-gray-100 text-sm">{t.members.map((m) => (
          <li key={m.email} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <span><b>{m.name ?? m.email}</b>{m.name && <span className="text-gray-600"> · {m.email}</span>}
              <span className="block text-xs text-gray-700">{ROLE[m.role]}{m.client && ` (${m.client})`} · {m.joined ? 'Signed up' : 'Not signed up yet: they sign up with this email'}</span></span>
            <button type="button" onClick={() => act(removeMember(m.email))} className="min-h-8 rounded-lg border border-gray-300 px-3 text-xs font-semibold text-gray-800 hover:bg-gray-50">Remove</button>
          </li>))}
        </ul>)}
      <form onSubmit={add} className="grid gap-2 sm:grid-cols-[1fr_auto_auto_auto] sm:items-end">
        <label className="block text-sm font-semibold text-gray-800">Email<input required type="email" className="form-input-base mt-1 w-full" value={v.email} onChange={(e) => setV({ ...v, email: e.target.value })} /></label>
        <label className="block text-sm font-semibold text-gray-800">Role
          <select className="form-input-base mt-1 w-full" value={v.role} onChange={(e) => setV({ ...v, role: e.target.value })}>
            <option value="assistant">Assistant</option><option value="owner">Owner</option></select></label>
        {v.role === 'owner' && (
          <label className="block text-sm font-semibold text-gray-800">Client
            <select required className="form-input-base mt-1 w-full" value={v.client_id} onChange={(e) => setV({ ...v, client_id: e.target.value })}>
              <option value="">Choose</option>{t.clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>)}
        <button type="submit" className="min-h-10 rounded-lg bg-accent-600 px-4 text-sm font-semibold text-white hover:bg-accent-700">Add</button>
      </form>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      {sample && (
        <div className="rounded-lg bg-gray-50 p-3 text-sm text-gray-800">
          {t.acting === 'assistant'
            ? <>You are trying this practice as an assistant: Approve is refused. <button type="button" onClick={() => actAs('ca')} className="font-semibold text-accent-700 underline">Back to the CA</button></>
            : <>Practice only: <button type="button" onClick={() => actAs('assistant')} className="font-semibold text-accent-700 underline">try your practice as an assistant</button> to see what they can and cannot do.</>}
        </div>)}
    </section>
  );
}
