import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { CheckCircle2, Loader2, MousePointerClick } from 'lucide-react';
import { caseAction, caseHref, clientPageHref, getCase, getCases, getClients, post, resetPractice } from './api';
import People from './components/clients/People';
import ClientList from './components/clients/ClientList';
import CaseQueue, { GROUPS } from './components/case/CaseQueue';
import CaseDetail from './components/case/CaseDetail';
import { READ_AS } from './components/case/caseWords';
import DemoControls from './components/demo/DemoControls';
import StressTest from './components/demo/StressTest';
import { QUICK_STEPS } from './components/demo/quickSteps';
import BillUpload from './components/bills/BillUpload';
import ReadBack from './components/bills/ReadBack';
import { CostsAndJobs, ImsList, NotChased } from './components/bills/Worklists';
import DemoGuide from './components/demo/DemoGuide';
import { caseFromHash, useHash } from './pages/work/Today';
import { ClientSwitcher } from './components/shell/AccountBar';
import { setHashParam, splitHash } from './route';

// One client's workspace and its work lists. Loaded when first needed (App prefetches it once the page is idle), so the
// landing page does not download it.
const POLL_MS = 2000;

// One client's workspace. `account` is set in real mode (signed-in CA); the demo has none.
export default function Workspace({ account }) {
  const demo = !account || account.sample;
  const simulationNotice = demo && account?.client?.kind !== 'client' ? 'Sample workspace · Simulated GST data' : 'GST portal data is simulated';
  const hash = useHash();
  const { path, params } = splitHash(hash);
  const guideEntry = path === 'quick';
  const guideParam = params.get('guide');
  // Only walkthrough links carry guide mode. Opening a regular case or page exits it.
  const guided = demo && (guideEntry || (path.startsWith('case/') && ['quick', 'presenter'].includes(guideParam)));
  const guideMode = guideParam === 'presenter' ? 'presenter' : 'quick';
  const [data, setData] = useState(null);
  const [clients, setClients] = useState([]);
  const [selectedId, setSelectedId] = useState(() => caseFromHash()?.case ?? null);
  const [loadedDetail, setDetail] = useState(null);
  const detail = loadedDetail?.case_id === selectedId ? loadedDetail : null;
  const currentCase = useRef(selectedId);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);
  const [busy, setBusy] = useState(false);
  const startStep = guideMode === 'quick' ? Math.max(0, QUICK_STEPS.findIndex((step) => step.id === params.get('step') && step.id)) : 0;
  const [guideStep, setGuideStep] = useState(() => guideEntry ? startStep : Number(sessionStorage.getItem('guide') ?? 0));
  const guide = guided ? guideStep : null;
  useEffect(() => {
    if (!guideEntry || !guided) return;
    sessionStorage.setItem('guide', String(startStep));
    setGuideStep(startStep);
  }, [guideEntry, guided, startStep]);
  const setGuide = (step) => {
    sessionStorage.setItem('guide', step);
    setGuideStep(step);
  };
  const closeGuide = () => { window.location.hash = caseFromHash()?.case ? path : 'cases'; };
  const showParam = () => { const g = splitHash(window.location.hash).params.get('show'); return GROUPS[g] ? g : null; };
  const [group, setGroupState] = useState(() => showParam() ?? 'all');  // the case list's filter; the tiles set it too
  // the filter is kept in the address of the cases page (#cases?show=you), so Back from a case returns to it
  const setGroup = (g) => {
    setGroupState(g);
    if (path === 'cases') setHashParam('show', g, 'all');
    const active = data?.cases.find((c) => c.case_id === selectedId);
    if (!active || GROUPS[g].has(active.status)) return;
    if (path.startsWith('case/')) {
      window.location.hash = clientPageHref('cases', g === 'all' ? {} : { show: g });
    } else {
      setSelectedId(null);
      setDetail(null);
    }
  };
  const [headerH, setHeaderH] = useState(0);  // the sticky header's height: the case panel sticks just below it
  const watching = useRef(null);
  const header = useCallback((el) => {  // measured as soon as the header is in the page, and again when it wraps
    watching.current?.disconnect();
    if (!el) return;
    setHeaderH(el.offsetHeight);
    watching.current = new ResizeObserver(() => setHeaderH(el.offsetHeight));
    watching.current.observe(el);
  }, []);
  // a chosen case gets its own address, so it opens as a tab and Back returns to the last one
  const select = (id) => {
    if (id) window.location.hash = caseHref(id);
    else setSelectedId(null);
  };
  useEffect(() => {
    const c = caseFromHash()?.case;
    if (c) setSelectedId(c);
    else if (splitHash(window.location.hash).path === 'cases') { setSelectedId(null); setDetail(null); setGroupState(showParam() ?? 'all'); }
  }, [hash]);  // eslint-disable-line react-hooks/exhaustive-deps

  useLayoutEffect(() => {
    currentCase.current = selectedId;
    if (selectedId && window.innerWidth < 900) window.scrollTo({ top: 0, behavior: 'instant' });
  }, [selectedId]);

  const refresh = useCallback(async () => {
    if (document.hidden) return;  // a background tab doesn't poll
    const same = (d) => (prev) => (JSON.stringify(prev) === JSON.stringify(d) ? prev : d);  // nothing new: no re-render
    try {
      const d = await getCases();
      setData(same(d));
      if (currentCase.current !== selectedId) return;
      if (selectedId) {
        const nextDetail = await getCase(selectedId);
        if (currentCase.current !== selectedId) return;
        setDetail(same(nextDetail));
      }
      setError(null);
    } catch (e) {
      if (e.status === 401 && account) account.onSignedOut();
      else if (currentCase.current === selectedId) setError(e.message);
    }
  }, [selectedId, account]);

  useEffect(() => { if (!account) getClients().then(setClients).catch((e) => setError(e.message)); }, [account]);
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, POLL_MS);
    return () => clearInterval(t);
  }, [refresh]);

  // What just happened, shown for a few seconds after an action (quoted from the case's own history).
  const [done, setDone] = useState(null);
  useEffect(() => {
    if (!done) return undefined;
    const t = setTimeout(() => setDone(null), 4000);
    return () => clearTimeout(t);
  }, [done]);

  // One request at a time; buttons stay disabled while it runs (sending a voice note takes a few seconds).
  const act = async (fn) => {
    setBusy(true);
    setToast(null);
    setDone(null);
    try {
      const said = await fn();
      if (typeof said === 'string') setDone(said);
    } catch (e) {
      setToast(e.message);
    } finally {
      setBusy(false);
      refresh();
    }
  };
  // the toast is the last timeline line: a reply code reads as words, and no line ends in two full stops
  const on = (action) => (body) => act(async () => {
    const said = (await caseAction(selectedId, action, body))?.timeline?.at(-1)?.summary;
    return said ? (READ_AS[said] ?? said).replace(/\.\.(?=\s|$)/g, '.') : 'Done.';
  });

  const cases = data?.cases ?? [];
  // on a wide screen, open the first case that needs you (the address is left alone, so Back and tabs are unchanged)
  useEffect(() => {
    if (selectedId || guide !== null || window.innerWidth < 900 || caseFromHash()) return;
    const shown = cases.filter((c) => GROUPS[group].has(c.status));
    const first = shown.find((c) => GROUPS.you.has(c.status)) ?? shown[0];
    if (first) setSelectedId(first.case_id);
  }, [data, selectedId, guide, group]);  // eslint-disable-line react-hooks/exhaustive-deps
  // the next case waiting on the CA or owner, other than the one on screen (the queue's own order)
  const mine = cases.find((c) => c.case_id !== selectedId && ['waiting_approval', 'waiting_ca', 'needs_retry'].includes(c.status));
  const nextHref = mine ? caseHref(mine.case_id) : null;
  // the reply (or the passing day) a case waits for is answered right where it says it is waiting
  const waits = ['reply', 'event'].includes(detail?.waiting?.type);
  const replies = { onDay: () => on('day')({ run: data?.run }), onReply: (text) => on('reply')({ text, run: data?.run }) };

  return (
    <div className="min-h-screen">
      {guide !== null && <DemoGuide step={guide} setStep={setGuide} mode={guideMode} fresh={guideEntry} onClose={closeGuide} />}
      {error && <div role="alert" className="bg-red-50 text-red-700 text-sm px-6 py-2">{error}</div>}
      {busy && (
        <div role="status" className="no-print fixed bottom-24 right-6 z-50 animate-fade-in-up inline-flex items-center gap-2 rounded-full bg-accent-800 px-4 py-2 text-sm font-semibold text-white shadow-lg">
          <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin motion-reduce:animate-none" />Working…
        </div>
      )}
      {done && !busy && !(toast || data?.last_error) && (
        <div role="status" className="no-print fixed bottom-24 right-6 z-50 max-w-md animate-fade-in-up inline-flex items-start gap-2 rounded-xl bg-emerald-700 px-4 py-3 text-sm text-white shadow-lg">
          <CheckCircle2 aria-hidden="true" className="mt-0.5 w-4 h-4 shrink-0" /><span className="line-clamp-3">{done}</span>
        </div>
      )}
      {(toast || data?.last_error) && (
        <div role="alert" className="fixed bottom-24 right-6 z-50 max-w-md rounded-xl bg-red-600 text-white text-sm px-4 py-3 shadow-lg animate-fade-in-up">
          {toast || data.last_error}
          {toast && <button type="button" className="ml-3 underline" onClick={() => setToast(null)}>Dismiss</button>}
        </div>
      )}
      <header ref={header} className={`material no-print border-b border-gray-200 px-6 py-2 flex flex-wrap items-center gap-x-4 gap-y-2 ${guide === null ? 'min-[900px]:sticky min-[900px]:top-0 z-30' : ''} ${selectedId && guide === null ? 'max-[899px]:hidden' : ''}`}>
        <h1 className="text-[1.75rem] font-bold leading-tight tracking-tight text-gray-900 focus:outline-none">Cases</h1>
        {account && <ClientSwitcher account={account} />}
        <p className="ml-auto text-xs text-gray-600">{simulationNotice}</p>
      </header>
      <main className={`p-6 grid gap-5 grid-cols-1 animate-fade-in-up min-[900px]:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] ${demo && !account ? 'min-[1440px]:grid-cols-[224px_minmax(0,1.2fr)_minmax(0,1fr)]' : ''}`}>
        {!account && <div className="hidden min-[1440px]:block"><ClientList clients={clients} /></div>}
        <section className={`space-y-5 ${selectedId && guide === null ? 'max-[899px]:hidden' : ''}`} aria-label="Cases">
          <CaseQueue cases={cases} readiness={data?.readiness} atStake={data?.at_stake} parts={data?.at_stake_parts} selectedId={selectedId} onSelect={select} loading={!data} group={group} onGroup={setGroup} />
          <details open={guide !== null || undefined} className="card group">  {/* the demo guide points at buttons in here */}
            <summary className="min-h-11 cursor-pointer select-none px-5 py-3 text-sm font-semibold text-gray-800">More for this client: add a bill photo, read-back, bills not chased, IMS list, costs</summary>
            <div className="space-y-5 px-1 pb-3">
              <BillUpload busy={busy} act={act} onOpen={select} />
              <ReadBack busy={busy} act={act} />
              <NotChased rows={data?.not_chased} />
              <ImsList busy={busy} act={act} />
              <CostsAndJobs busy={busy} act={act} />
            </div>
          </details>
        </section>
        <section key={selectedId ?? ''} style={guide === null ? { '--stick': `${headerH + 16}px` } : undefined}
                 className={`card p-5 space-y-5 self-start min-[900px]:sticky min-[900px]:overflow-y-auto ${!selectedId && guide === null ? 'max-[899px]:hidden' : ''} ${guide === null ? 'min-[900px]:top-[var(--stick)] min-[900px]:max-h-[calc(100vh-var(--stick)-1rem)]'
          : 'min-[900px]:top-28 min-[900px]:max-h-[calc(100vh-8rem)]' /* below the demo guide strip */}`} aria-label="Case detail">
          {selectedId && guide === null && <div className="no-print -mb-2 min-[900px]:hidden">
            <a href={clientPageHref('cases', group === 'all' ? {} : { show: group })} className="inline-flex min-h-10 items-center text-sm font-semibold text-accent-700 underline">← Back to the cases</a>
            <p className="text-xs text-gray-600">{simulationNotice}</p>
          </div>}
          {detail
            ? <CaseDetail key={detail.case_id} detail={detail} busy={busy} channel={data?.channel} demo={demo} guided={guide !== null}
                          onApprove={(approve, sha256, more) => on('approve')({ approve, sha256, ...more })}
                          onAskOwner={() => act(async () => { await caseAction(selectedId, 'ask-owner'); return "Sent to the owner's phone: they tap Send or Don't send."; })}
                          onDecide={on('decide')} onRetry={() => on('retry')()} onCheck={() => on('check')({ run: data?.run })}
                          nextHref={nextHref}
                          controls={waits && <DemoControls detail={detail} busy={busy} demo={guide !== null} {...replies} />} />
            : selectedId && !error  // on an error the alert says why; no endless spinner
              ? <div role="status" className="flex flex-col items-center gap-3 py-10 text-center text-gray-600">  {/* a client's first open sets up its month: seconds, not a blank */}
                  <Loader2 aria-hidden="true" className="h-8 w-8 animate-spin text-accent-700 motion-reduce:animate-none" />
                  <p className="text-base font-medium">Opening the case…</p>
                  <p className="text-sm">The first time you open a client, setting up its month takes a few seconds.</p>
                </div>
              : <div className="flex flex-col items-center gap-3 py-10 text-center text-gray-500">
                <span aria-hidden="true" className="grid h-12 w-12 place-items-center rounded-full bg-accent-100 text-accent-700"><MousePointerClick className="w-6 h-6" /></span>
                <p className="text-base font-medium">Select a case to see what it is waiting for.</p>
              </div>}
          {demo && detail && <StressTest key={`stress-${detail.case_id}`} detail={detail} busy={busy} act={act} />}
          <DemoControls detail={waits ? null : detail} busy={busy} demo={demo} {...replies}
                        onReset={() => window.confirm(account?.sample ? 'Start every client of the practice over?' : 'Start every case over?') && act(async () => { await (account?.sample ? resetPractice() : post('/api/reset')); setDetail(null); setSelectedId(null); window.location.hash = 'cases'; })} />
        </section>
      </main>
      {/* every simulation is labelled: a quiet line at the foot of the page */}
      <p className="no-print px-6 py-4 text-xs text-gray-500">
        Simulated: {account?.client?.kind === 'client'
          ? 'mock GST portal; apply IMS actions on the real portal by hand.' : 'mock GST portal and fictional data.'}{' '}
        {!data ? 'Loading…'
          : data.channel === 'telegram' ? (account && !account.sample ? 'Telegram messages are real and go only to people linked on the People page.' : 'Telegram messages are real and go only to the demo chat.')
          : 'Messages are simulated.'}
        {guide !== null && data?.llm && ` · Last AI answer: ${data.llm}`}
      </p>
    </div>
  );
}
