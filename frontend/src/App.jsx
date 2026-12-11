import React, { Suspense, useCallback, useEffect, useRef, useState } from 'react';
import PageError from './components/shell/PageError';
import { BadgeCheck, CheckCircle2, FolderUp, LogOut, Users, Loader2, MousePointerClick, Plus, Presentation } from 'lucide-react';
import { addSampleClient, caseAction, caseHref, getCase, getCases, getClients, getMe, getMode, getMyClients, post, resetPractice, setWorkspace, signOut, startDemo, whenSignedOut } from './api';
import SignIn from './components/landing/SignIn';
import Landing from './components/landing/Landing';
import { AddClient, ClientFiles } from './components/clients/ClientSetup';
import People from './components/clients/People';
import ClientList from './components/clients/ClientList';
import CaseQueue, { GROUPS } from './components/case/CaseQueue';
import CaseDetail from './components/case/CaseDetail';
import DemoControls from './components/demo/DemoControls';
import BillUpload from './components/bills/BillUpload';
import ReadBack from './components/bills/ReadBack';
import { CostsAndJobs, ImsList, NotChased } from './components/bills/Worklists';
import DemoGuide from './components/demo/DemoGuide';
import Proof from './components/landing/Proof';
import { caseFromHash, transition, useHash } from './pages/work/Today';
import Shell from './components/shell/Shell';
import SessionLine from './components/shell/SessionLine';
import { PAGES } from './pages';
import { routeFor, setHashParam, splitHash } from './route';

const POLL_MS = 2000;

// One client's workspace. `account` is set in real mode (signed-in CA); the demo has none.
function Workspace({ account }) {
  const demo = !account || account.sample;  // the sample practice keeps the demo's buttons
  const [data, setData] = useState(null);
  const [clients, setClients] = useState([]);
  const [selectedId, setSelectedId] = useState(() => caseFromHash()?.case ?? null);
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);
  const [busy, setBusy] = useState(false);
  // the demo guide's step, or null when closed; kept for the tab, since its cases are on several clients
  const [guide, setGuideState] = useState(() => { const g = sessionStorage.getItem('guide'); return g === null ? null : Number(g); });
  const setGuide = (g) => {
    if (g === null) { sessionStorage.removeItem('guide'); sessionStorage.removeItem('guide-picks'); } else sessionStorage.setItem('guide', g);
    setGuideState(g);
  };
  const [proof, setProof] = useState(false);
  const showParam = () => { const g = splitHash(window.location.hash).params.get('show'); return GROUPS[g] ? g : null; };
  const [group, setGroupState] = useState(() => showParam() ?? 'all');  // the case list's filter; the tiles set it too
  // the filter is kept in the address of the cases page (#cases?show=you), so Back from a case returns to it
  const setGroup = (g) => { setGroupState(g); if (splitHash(window.location.hash).path === 'cases') setHashParam('show', g, 'all'); };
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
    if (id) { window.location.hash = caseHref(id); if (window.innerWidth < 900) window.scrollTo(0, 0); } else setSelectedId(null);
  };
  const hash = useHash();
  useEffect(() => {
    const c = caseFromHash()?.case;
    if (c) setSelectedId(c);
    else if (splitHash(window.location.hash).path === 'cases') { setSelectedId(null); setDetail(null); const g = showParam(); if (g) setGroupState(g); }
  }, [hash]);  // eslint-disable-line react-hooks/exhaustive-deps

  const shown = useRef(null);  // the case the panel last showed: a different one slides in
  const refresh = useCallback(async () => {
    if (document.hidden) return;  // a background tab doesn't poll
    const same = (d) => (prev) => (JSON.stringify(prev) === JSON.stringify(d) ? prev : d);  // nothing new: no re-render
    try {
      const d = await getCases();
      setData(same(d));
      if (selectedId) {
        const d = await getCase(selectedId);
        if (shown.current === selectedId) setDetail(same(d));  // a poll of the same case: no motion
        else { shown.current = selectedId; transition(() => setDetail(d)); }
      } else shown.current = null;
      setError(null);
    } catch (e) {
      if (e.status === 401 && account) account.onSignedOut();
      else setError(e.message);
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
  const on = (action) => (body) => act(async () => (await caseAction(selectedId, action, body))?.timeline?.at(-1)?.summary ?? 'Done.');

  const cases = data?.cases ?? [];
  // on a wide screen, open the first case that needs you (the address is left alone, so Back and tabs are unchanged)
  useEffect(() => {
    if (selectedId || guide !== null || window.innerWidth < 900 || caseFromHash()) return;
    const first = [...cases].sort((a, b) => a.title.localeCompare(b.title)).find((c) => GROUPS.you.has(c.status));
    if (first) setSelectedId(first.case_id);
  }, [data, selectedId, guide]);  // eslint-disable-line react-hooks/exhaustive-deps
  // the next case waiting on the CA or owner, other than the one on screen (the queue's own order)
  const mine = cases.find((c) => c.case_id !== selectedId && ['waiting_approval', 'waiting_ca', 'needs_retry'].includes(c.status));
  const nextHref = mine ? caseHref(mine.case_id) : null;
  // the reply (or the passing day) a case waits for is answered right where it says it is waiting
  const waits = ['reply', 'event'].includes(detail?.waiting?.type);
  const replies = { onDay: () => on('day')({ run: data?.run }), onReply: (text) => on('reply')({ text, run: data?.run }) };

  return (
    <div className="min-h-screen">
      {guide !== null && <DemoGuide step={guide} setStep={setGuide} onClose={() => setGuide(null)} />}
      {proof && <Proof onClose={() => setProof(false)} />}
      {error && <div role="alert" className="bg-red-50 text-red-700 text-sm px-6 py-2">{error}</div>}
      {busy && (
        <div role="status" className="no-print fixed bottom-6 right-6 z-50 max-[639px]:bottom-24 animate-fade-in-up inline-flex items-center gap-2 rounded-full bg-accent-800 px-4 py-2 text-sm font-semibold text-white shadow-lg">
          <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin motion-reduce:animate-none" />Working…
        </div>
      )}
      {done && !busy && !(toast || data?.last_error) && (
        <div role="status" className="no-print fixed bottom-6 right-6 z-50 max-[639px]:bottom-24 max-w-md animate-fade-in-up inline-flex items-start gap-2 rounded-xl bg-emerald-700 px-4 py-3 text-sm text-white shadow-lg">
          <CheckCircle2 aria-hidden="true" className="mt-0.5 w-4 h-4 shrink-0" /><span className="line-clamp-3">{done}</span>
        </div>
      )}
      {(toast || data?.last_error) && (
        <div role="alert" className="fixed bottom-6 right-6 z-50 max-[639px]:bottom-24 max-w-md rounded-xl bg-red-600 text-white text-sm px-4 py-3 shadow-lg animate-fade-in-up">
          {toast || data.last_error}
          {toast && <button type="button" className="ml-3 underline" onClick={() => setToast(null)}>Dismiss</button>}
        </div>
      )}
      <header ref={header} className={`material no-print border-b border-gray-200 px-6 py-2 flex flex-wrap items-center gap-x-4 gap-y-2 ${guide === null ? 'min-[900px]:sticky min-[900px]:top-0 z-30' : ''} ${selectedId && guide === null ? 'max-[899px]:hidden' : ''}`}>
        <h1 className="text-[1.75rem] font-bold leading-tight tracking-tight text-gray-900 focus:outline-none">Cases</h1>
        {account && <ClientSwitcher account={account} />}
        <SessionLine inline={Boolean(account)} />
        <div className="ml-auto flex items-center gap-2">
          <button type="button" onClick={() => setProof(true)}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 text-sm font-semibold text-gray-700 hover:bg-gray-50">
            <BadgeCheck className="w-4 h-4" />Proof
          </button>
          {account && !account.sample && <AccountMenu account={account} />}
          {demo && guide === null && (
            <button type="button" onClick={() => setGuide(0)}
                    className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 text-sm font-semibold text-gray-700 hover:bg-gray-50">
              <Presentation className="w-4 h-4" />Demo guide
            </button>
          )}
        </div>
      </header>
      <main className={`p-6 grid gap-5 grid-cols-1 animate-fade-in-up min-[900px]:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] ${demo && !account ? 'min-[1440px]:grid-cols-[224px_minmax(0,1.2fr)_minmax(0,1fr)]' : ''}`}>
        {!account && <div className="hidden min-[1440px]:block"><ClientList clients={clients} /></div>}
        <section className={`space-y-5 ${selectedId && guide === null ? 'max-[899px]:hidden' : ''}`} aria-label="Cases">
          <CaseQueue cases={cases} readiness={data?.readiness} atStake={data?.at_stake} parts={data?.at_stake_parts} selectedId={selectedId} onSelect={select} loading={!data} group={group} onGroup={setGroup} />
          <details open={guide !== null || undefined} className="card group">  {/* the demo guide points at buttons in here */}
            <summary className="min-h-11 cursor-pointer select-none px-5 py-3 text-sm font-semibold text-gray-800">More for this client: add a bill photo, read-back, bills not chased, IMS list, costs</summary>
            <div className="space-y-5 px-1 pb-3">
              <BillUpload busy={busy} act={act} onOpen={select} />
              <ReadBack busy={busy} act={act} demo={demo} />
              <NotChased rows={data?.not_chased} />
              <ImsList busy={busy} act={act} />
              <CostsAndJobs busy={busy} act={act} />
            </div>
          </details>
        </section>
        <section style={guide === null ? { '--stick': `${headerH + 16}px` } : undefined}
                 className={`vt-case card p-5 space-y-5 self-start min-[900px]:sticky min-[900px]:overflow-y-auto ${!selectedId && guide === null ? 'max-[899px]:hidden' : ''} ${guide === null ? 'min-[900px]:top-[var(--stick)] min-[900px]:max-h-[calc(100vh-var(--stick)-1rem)]'
          : 'min-[900px]:top-28 min-[900px]:max-h-[calc(100vh-8rem)]' /* below the demo guide strip */}`} aria-label="Case detail">
          {selectedId && guide === null && (
            <a href={`#cases${group === 'all' ? '' : `?show=${group}`}`} className="no-print -mb-2 inline-flex min-h-10 items-center gap-1 text-sm font-semibold text-accent-700 underline min-[900px]:hidden">← Back to the cases</a>
          )}
          {detail
            ? <CaseDetail key={detail.case_id} detail={detail} busy={busy} channel={data?.channel} demo={demo}
                          onApprove={(approve, sha256, more) => on('approve')({ approve, sha256, ...more })}
                          onAskOwner={() => act(async () => { await caseAction(selectedId, 'ask-owner'); return "Sent to the owner's phone: they tap Send or Don't send."; })}
                          onDecide={on('decide')} onRetry={() => on('retry')()} onCheck={() => on('check')({ run: data?.run })}
                          nextHref={nextHref}
                          controls={waits && <DemoControls detail={detail} busy={busy} demo={demo} {...replies} />} />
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
        {data?.llm && ` · Last AI answer: ${data.llm}`}
      </p>
    </div>
  );
}

const pill = 'inline-flex whitespace-nowrap items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50';

function ClientSwitcher({ account }) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm text-gray-600 sm:border-l sm:border-gray-200 sm:pl-4">
      <label htmlFor="client-pick" className="sr-only">Client</label>
      <select id="client-pick" className="form-input-base w-auto max-w-full py-1.5 font-semibold text-gray-900" value={account.clientId}
              onChange={(e) => account.onSwitch(Number(e.target.value))}>
        {account.clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
      {!account.sample && <>  {/* the sample practice is fixed: no people to link, no files, no new clients */}
        {account.client?.ready && <button type="button" className={pill} onClick={account.onPeople}><Users className="w-4 h-4" />People</button>}
        {account.client?.kind === 'client' && <button type="button" className={pill} onClick={account.onFiles}><FolderUp className="w-4 h-4" />Files</button>}
        <button type="button" className={pill} onClick={account.onAddClient}><Plus className="w-4 h-4" />Add client</button>
        <button type="button" className={pill} onClick={account.onAddSample}><Plus className="w-4 h-4" />Sample client</button>
      </>}
    </div>
  );
}

function AccountMenu({ account }) {
  if (account.sample) return null;  // the banner already says the practice is fictional
  return (
    <span className="flex items-center gap-2 text-sm text-gray-600">
      <span className="hidden sm:inline">{account.me.name}</span>
      <button type="button" className={pill} onClick={account.onSignOut}><LogOut className="w-4 h-4" />Sign out</button>
    </span>
  );
}

const lastClient = { // per-browser convenience only: which client was open last
  get: () => { try { return Number(localStorage.getItem('vs-client')) || null; } catch { return null; } },
  set: (id) => { try { localStorage.setItem('vs-client', String(id)); } catch { /* private window */ } },
};

// The top bar on real-mode pages that aren't a client's workspace (adding a client, its files).
function Bar({ account }) {
  return (
    <header className="border-b border-gray-200 bg-white px-6 py-3 flex flex-wrap items-center gap-x-4 gap-y-2">
      <div className="flex items-center gap-2.5">
        <span aria-hidden="true" className="grid h-8 w-8 place-items-center rounded-lg bg-accent-600 font-display text-lg font-bold text-white">V</span>
        <h1 className="text-xl font-display font-bold text-gray-900">Vouchsafe <span className="font-medium text-gray-400">CA workspace</span></h1>
      </div>
      {account.clients.length > 0 && <ClientSwitcher account={account} />}
      <div className="ml-auto"><AccountMenu account={account} /></div>
    </header>
  );
}

// Demo mode opens the sample workspace straight away; real mode needs a signed-in CA and one of their clients.
export default function App() {
  const [mode, setMode] = useState(null);
  const [me, setMe] = useState(undefined);  // undefined: still checking; null: signed out
  const [clients, setClients] = useState([]);
  const [clientId, setClientId] = useState(null);
  const [view, setView] = useState(null);   // null: the client's cases; 'add': new client; 'files': its uploads
  const [version, setVersion] = useState(0); // new files restart the client's workspace on the server
  const [error, setError] = useState(null);
  const [sample, setSample] = useState(false);  // the public demo: a private copy of the sample practice
  const hash = useHash();  // '#today', or '#case/<client>/<case>' from the Today page

  const choose = (id, list = clients) => {
    setWorkspace(id); lastClient.set(id); setClientId(id);
    setView(list.find((c) => c.id === id)?.ready === false ? 'files' : null);
  };
  const load = async () => {
    try {
      const got = await getMode();
      const m = got.mode;
      setMode(m); setSample(Boolean(got.sample));
      if (m !== 'real') return;
      let u = await getMe().catch((e) => { if (e.status === 401) return null; throw e; });
      if (!u && got.sample) { await startDemo(); u = await getMe(); }  // no sign-in: this visitor's own practice
      setMe(u);
      if (!u) return;
      const cs = await getMyClients();
      setClients(cs);
      // a shop owner's account opens on the shop's own screen; a CA keeps the page asked for
      if (cs.length && cs.every((c) => c.role === 'owner') && ['', '#today'].includes(window.location.hash)) window.location.hash = 'owner';
      const want = caseFromHash()?.client ?? lastClient.get();
      if (cs.length) choose(cs.some((c) => c.id === want) ? want : cs[0].id, cs);
    } catch (e) {
      setError(e.message);
    }
  };
  useEffect(() => { load(); }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  // choosing a page in the menu leaves the add-client, files and people screens
  const shown = useRef(hash);
  useEffect(() => { if (shown.current !== hash) { shown.current = hash; setView(null); } }, [hash]);
  useEffect(() => {  // a case link, or a page link with ?client= (Today's return pack per client), switches client
    const asked = caseFromHash()?.client ?? Number(splitHash(hash).params.get('client') ?? NaN);
    if (clients.some((x) => x.id === asked) && asked !== clientId) choose(asked);
  }, [hash, clients]);  // eslint-disable-line react-hooks/exhaustive-deps

  const signedOut = () => { setWorkspace(null); setClientId(null); setClients([]); setView(null); setMe(null); };
  const added = (c) => { const list = [...clients.filter((x) => x.id !== c.id), c]; setClients(list); choose(c.id, list); };
  const account = me && {
    sample, me, clients, clientId, client: clients.find((c) => c.id === clientId),
    onSwitch: (id) => choose(id),
    onSignedOut: sample ? () => window.location.reload() : signedOut,  // a dropped practice copy: start a fresh one
    onSignOut: () => signOut().finally(signedOut),
    onAddClient: () => setView('add'),
    onFiles: () => setView('files'),
    onPeople: () => setView('people'),
    onAddSample: async () => { try { added(await addSampleClient()); } catch (e) { setError(e.message); } },
  };
  useEffect(() => whenSignedOut(account ? account.onSignedOut : null));  // any page, not only Cases

  if (error) return <p role="alert" className="p-6 text-red-700">{error}</p>;
  const real = mode === 'real';
  const pages = PAGES.filter((p) => p.mode === 'both' || p.mode === (real ? 'real' : 'demo'));
  const page = pages.find((p) => p.path === routeFor(hash, real && !sample));  // the sample practice opens on the landing page
  const landing = (!real || sample) && !page;  // the public demo opens on the landing page (the back button returns to it)
  // The landing needs no sign-in, so it draws now; the visitor's practice is made behind it (its one instance stays mounted).
  if (mode === 'real' && sample && me === undefined && landing) return <Landing clients={clients} />;
  if (mode === null || (mode === 'real' && me === undefined)) return <p className="p-6 text-gray-500">Loading…</p>;
  if (real && !me) return <SignIn onDone={() => { window.location.hash = 'today'; load(); }} />;
  if (landing) return <Landing clients={clients} />;
  const shell = (children, current = page?.path ?? 'cases') => <Shell pages={pages} current={current}>{children}</Shell>;
  if (page?.component) return shell(
    <PageError key={page.path}>
      <Suspense fallback={<p role="status" className="p-6 text-sm text-gray-600">Loading the page…</p>}>
        <page.component key={clientId} demo={!real || sample} />
      </Suspense>
    </PageError>);  // another client: fresh data; another page: a fresh chance to load
  if (!real) return shell(<Workspace />);
  if (view === 'add') return shell(
    <><Bar account={account} /><AddClient onAdded={added} onCancel={() => (clientId == null ? setView(null) : choose(clientId))} /></>
  );
  if (clientId == null) return shell(
    <><Bar account={account} />
      <main className="px-6 py-16 flex justify-center">
        <div className="card max-w-md p-6 space-y-4 text-center">
          <h2 className="text-xl font-display font-bold text-gray-900">Welcome, {me.name}</h2>
          <p className="text-sm text-gray-600">Add your first client: their GSTIN, then their GSTR-2B and purchase register. Or try every step on the sample client first.</p>
          <div className="flex justify-center gap-2">
            <button type="button" className="inline-flex items-center gap-1.5 rounded-lg bg-accent-600 px-4 py-2 text-sm font-semibold text-white hover:bg-accent-700"
                    onClick={account.onAddClient}><Plus className="w-4 h-4" />Add a client</button>
            <button type="button" className={pill} onClick={account.onAddSample}><Plus className="w-4 h-4" />Sample client</button>
          </div>
        </div>
      </main>
    </>
  );
  if (view === 'people') return shell(
    <><Bar account={account} />
      <People client={account.client} />
      <p className="text-center"><button type="button" className={pill} onClick={() => setView(null)}>Back to the cases</button></p>
    </>
  );
  if (view === 'files') return shell(
    <><Bar account={account} />
      <ClientFiles client={account.client}
                   onChanged={(c) => { setClients(clients.map((x) => (x.id === c.id ? { ...x, ...c } : x))); setVersion(version + 1); }}
                   onOpen={() => setView(null)} />
    </>
  );
  return shell(<Workspace key={`${clientId}-${version}`} account={account} />);
}
