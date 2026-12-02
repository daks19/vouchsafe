import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, MousePointerClick, Presentation, ShieldAlert } from 'lucide-react';
import { caseAction, getCase, getCases, getClients, post } from './api';
import ClientList from './components/ClientList';
import Readiness from './components/Readiness';
import CaseQueue from './components/CaseQueue';
import StatTile from './components/ui/StatTile';
import CaseDetail from './components/CaseDetail';
import DemoControls from './components/DemoControls';
import BillUpload from './components/BillUpload';
import ReadBack from './components/ReadBack';
import DemoGuide from './components/DemoGuide';

const POLL_MS = 2000;

export default function App() {
  const [data, setData] = useState(null);
  const [clients, setClients] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);
  const [busy, setBusy] = useState(false);
  const [guide, setGuide] = useState(null);  // the demo guide's step, or null when closed

  const refresh = useCallback(async () => {
    try {
      const d = await getCases();
      setData(d);
      if (selectedId) setDetail(await getCase(selectedId));
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, [selectedId]);

  useEffect(() => { getClients().then(setClients).catch((e) => setError(e.message)); }, []);
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, POLL_MS);
    return () => clearInterval(t);
  }, [refresh]);

  // One request at a time; buttons stay disabled while it runs (sending a voice note takes a few seconds).
  const act = async (fn) => {
    setBusy(true);
    setToast(null);
    try {
      await fn();
    } catch (e) {
      setToast(e.message);
    } finally {
      setBusy(false);
      refresh();
    }
  };
  const on = (action) => (body) => act(() => caseAction(selectedId, action, body));

  const cases = data?.cases ?? [];
  const client = clients.find((c) => c.active);
  const count = (...s) => cases.filter((c) => s.includes(c.status)).length;

  return (
    <div className="min-h-screen">
      <div role="status" className="bg-amber-100 border-b border-amber-300 text-amber-900 text-sm px-6 py-2 flex items-center gap-2">
        <ShieldAlert className="w-4 h-4 shrink-0" />
        <span><b>SIMULATED:</b> mock GST portal and fictional data.{' '}
          {!data ? 'Loading…'
            : data.channel === 'telegram' ? 'Telegram messages are real and go only to the demo chat.'
            : 'Messages are simulated.'}
          {data?.llm && <span className="text-amber-800"> · Last AI answer: {data.llm}</span>}
        </span>
      </div>
      {guide !== null && <DemoGuide step={guide} setStep={setGuide} onClose={() => setGuide(null)}
                                    onSelect={setSelectedId} caseIds={cases.map((c) => c.case_id)} />}
      {error && <div role="alert" className="bg-red-50 text-red-700 text-sm px-6 py-2">{error}</div>}
      {busy && (
        <div role="status" className="no-print fixed bottom-6 right-6 z-10 inline-flex items-center gap-2 rounded-full bg-accent-800 px-4 py-2 text-sm font-semibold text-white shadow-lg">
          <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin motion-reduce:animate-none" />Working…
        </div>
      )}
      {(toast || data?.last_error) && (
        <div role="alert" className="fixed bottom-6 right-6 z-10 max-w-md rounded-xl bg-red-600 text-white text-sm px-4 py-3 shadow-lg">
          {toast || data.last_error}
          {toast && <button type="button" className="ml-3 underline" onClick={() => setToast(null)}>Dismiss</button>}
        </div>
      )}
      <header className="no-print border-b border-gray-200 bg-white px-6 py-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="flex items-center gap-2.5">
          <span aria-hidden="true" className="grid h-8 w-8 place-items-center rounded-lg bg-accent-600 font-display text-lg font-bold text-white">V</span>
          <h1 className="text-xl font-display font-bold text-gray-900">Vouchsafe <span className="font-medium text-gray-400">CA workspace</span></h1>
        </div>
        {client && <p className="text-sm text-gray-600 border-l border-gray-200 pl-4">Client: <span className="font-semibold text-gray-900">{client.name}</span></p>}
        <div className="ml-auto flex items-center gap-3">
          {data && <span className="rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-xs font-semibold text-gray-600">
            {data.channel === 'telegram' ? 'Live: Telegram demo chat' : 'Offline demo'}</span>}
          {guide === null && (
            <button type="button" onClick={() => setGuide(0)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-semibold text-gray-700 hover:bg-gray-50">
              <Presentation className="w-4 h-4" />Demo guide
            </button>
          )}
        </div>
      </header>
      <main className="p-6 grid gap-5 grid-cols-1 min-[900px]:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] min-[1440px]:grid-cols-[224px_minmax(0,1.2fr)_minmax(0,1fr)]">
        <div className="hidden min-[1440px]:block"><ClientList clients={clients} /></div>
        <section className="space-y-5" aria-label="Cases">
          <Readiness resolved={data?.readiness.resolved ?? 0} total={data?.readiness.total ?? 0}>
          <div className="grid grid-cols-4 gap-3">
            <StatTile value={cases.length - count('resolved')} label="Open" tone="neutral" />
            <StatTile value={count('waiting_approval', 'waiting_ca', 'needs_retry')} label="Waiting on you" tone="warning" strong />
            <StatTile value={count('waiting_reply', 'waiting_supplier')} label="Waiting on others" tone="accent" />
            <StatTile value={count('resolved')} label="Resolved" tone="success" />
          </div>
          </Readiness>
          <CaseQueue cases={cases} selectedId={selectedId} onSelect={setSelectedId} />
          <BillUpload busy={busy} act={act} onOpen={setSelectedId} />
          <ReadBack busy={busy} act={act} />
        </section>
        <section className={`card p-5 space-y-5 self-start min-[900px]:sticky min-[900px]:overflow-y-auto ${guide === null ? 'min-[900px]:top-4 min-[900px]:max-h-[calc(100vh-2rem)]'
          : 'min-[900px]:top-28 min-[900px]:max-h-[calc(100vh-8rem)]' /* below the demo guide strip */}`} aria-label="Case detail">
          {detail
            ? <CaseDetail key={detail.case_id} detail={detail} busy={busy} channel={data?.channel}
                          onApprove={(approve, sha256) => on('approve')({ approve, sha256 })}
                          onDecide={on('decide')} onRetry={() => on('retry')()} />
            : <div className="flex flex-col items-center gap-3 py-10 text-center text-gray-500">
                <span aria-hidden="true" className="grid h-12 w-12 place-items-center rounded-full bg-accent-100 text-accent-700"><MousePointerClick className="w-6 h-6" /></span>
                <p className="text-base font-medium">Select a case to see what it is waiting for.</p>
              </div>}
          <DemoControls detail={detail} busy={busy}
                        onDay={() => on('day')({ run: data?.run })} onReply={(text) => on('reply')({ text, run: data?.run })}
                        onReset={() => window.confirm('Start every case over?') && act(async () => { await post('/api/reset'); setDetail(null); setSelectedId(null); })} />
        </section>
      </main>
    </div>
  );
}
