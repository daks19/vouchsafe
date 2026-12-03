import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Camera, CheckCircle2, FileCheck2, FlaskConical, FolderUp, ListChecks, LogOut, Users, Loader2, MousePointerClick, Plus, Presentation, ShieldAlert, Store } from 'lucide-react';
import { addSampleClient, caseAction, getCase, getCases, getClients, getMe, getMode, getMyClients, post, setWorkspace, signOut } from './api';
import SignIn from './components/SignIn';
import { AddClient, ClientFiles } from './components/ClientSetup';
import People from './components/People';
import Readiness from './components/Readiness';
import CaseQueue from './components/CaseQueue';
import StatTile from './components/ui/StatTile';
import CaseDetail from './components/CaseDetail';
import DemoControls from './components/DemoControls';
import BillUpload from './components/BillUpload';
import ReadBack from './components/ReadBack';
import DemoGuide from './components/DemoGuide';
import PageHeader from './components/ui/PageHeader';

const POLL_MS = 2000;

// One client's workspace. `account` is set in real mode (signed-in CA); the demo has none.
function Workspace({ account }) {
  const demo = !account;
  const [data, setData] = useState(null);
  const [clients, setClients] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState(null);
  const [busy, setBusy] = useState(false);
  const [guide, setGuide] = useState(null);  // the demo guide's step, or null when closed
  const [group, setGroup] = useState('all');  // the case list's filter; the tiles set it too
  const [headerH, setHeaderH] = useState(0);  // the sticky header's height: the case panel sticks just below it
  const watching = useRef(null);
  const header = useCallback((el) => {  // measured as soon as the header is in the page, and again when it wraps
    watching.current?.disconnect();
    if (!el) return;
    setHeaderH(el.offsetHeight);
    watching.current = new ResizeObserver(() => setHeaderH(el.offsetHeight));
    watching.current.observe(el);
  }, []);
  const tile = (g) => ({ pressed: group === g, onClick: () => setGroup(group === g ? 'all' : g) });

  const refresh = useCallback(async () => {
    try {
      const d = await getCases();
      setData(d);
      if (selectedId) setDetail(await getCase(selectedId));
      setError(null);
    } catch (e) {
      if (e.status === 401 && account) account.onSignedOut();
      else setError(e.message);
    }
  }, [selectedId, account]);

  useEffect(() => { if (demo) getClients().then(setClients).catch((e) => setError(e.message)); }, [demo]);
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
  const client = clients.find((c) => c.active);
  const count = (...s) => cases.filter((c) => s.includes(c.status)).length;

  return (
    <Shell headerRef={header} sticky={guide === null} nav={demo ? (
        <>
          <NavItem icon={ListChecks} label="Cases" active href="#cases" />
          <NavItem icon={Camera} label="Bill photo" href="#bill-photo" />
          <NavItem icon={FileCheck2} label="Read-back" href="#read-back" />
          <RailLabel>Clients</RailLabel>
          {clients.map((c) => <RailClient key={c.name} name={c.name} active={c.active} />)}
        </>) : <AccountNav account={account} />}
      top={demo ? (
        <>
          {client && <p className="text-sm text-ink-muted border-l border-line pl-4">Client: <span className="font-semibold text-ink">{client.name}</span></p>}
          <div className="ml-auto flex items-center gap-3">
            {data && <ModeBadge>{data.channel === 'telegram' ? 'Live: Telegram demo chat' : 'Offline demo'}</ModeBadge>}
            {guide === null && (
              <button type="button" onClick={() => setGuide(0)} className={pill}><Presentation className="w-4 h-4" />Demo guide</button>
            )}
          </div>
        </>) : <AccountTop account={account}>{data && <ModeBadge>Real mode</ModeBadge>}</AccountTop>}
      banner={<>
      <div role="status" className="bg-amber-100 border-b border-amber-300 text-amber-900 text-sm px-6 py-2 flex items-center gap-2">
        <ShieldAlert className="w-4 h-4 shrink-0" />
        <span><b>SIMULATED:</b> mock GST portal and fictional data.{' '}
          {!data ? 'Loading…'
            : data.channel === 'telegram' ? (account ? 'Telegram messages are real and go only to people linked on the People page.' : 'Telegram messages are real and go only to the demo chat.')
            : 'Messages are simulated.'}
          {data?.llm && <span className="text-amber-800"> · Last AI answer: {data.llm}</span>}
        </span>
      </div>
      {guide !== null && <DemoGuide step={guide} setStep={setGuide} onClose={() => setGuide(null)}
                                    onSelect={setSelectedId} caseIds={cases.map((c) => c.case_id)} />}
      {error && <div role="alert" className="bg-red-50 text-red-700 text-sm px-6 py-2">{error}</div>}
      {busy && (
        <div role="status" className="no-print fixed bottom-6 right-6 z-10 animate-fade-in-up inline-flex items-center gap-2 rounded-full bg-accent-800 px-4 py-2 text-sm font-semibold text-white shadow-lg">
          <Loader2 aria-hidden="true" className="w-4 h-4 animate-spin motion-reduce:animate-none" />Working…
        </div>
      )}
      {done && !busy && !(toast || data?.last_error) && (
        <div role="status" className="no-print fixed bottom-6 right-6 z-10 max-w-md animate-fade-in-up inline-flex items-start gap-2 rounded-xl bg-emerald-700 px-4 py-3 text-sm text-white shadow-lg">
          <CheckCircle2 aria-hidden="true" className="mt-0.5 w-4 h-4 shrink-0" /><span>{done}</span>
        </div>
      )}
      </>}>
      {(toast || data?.last_error) && (
        <div role="alert" className="fixed bottom-6 right-6 z-10 max-w-md rounded-xl bg-red-600 text-white text-sm px-4 py-3 shadow-lg animate-fade-in-up">
          {toast || data.last_error}
          {toast && <button type="button" className="ml-3 underline" onClick={() => setToast(null)}>Dismiss</button>}
        </div>
      )}
      <main id="cases" className="scroll-mt-20 px-6 pt-5 pb-6 space-y-4 animate-fade-in-up">
        <PageHeader title="Cases" sub="Each case is a bill where the shop's books and the GST portal don't agree." />
        <div className="grid gap-5 grid-cols-1 min-[900px]:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <section className="space-y-5" aria-label="Cases">
          <Readiness resolved={data?.readiness.resolved ?? 0} total={data?.readiness.total ?? 0} loading={!data}>
          <div className="grid grid-cols-4 gap-2">
            <StatTile value={cases.length - count('resolved', 'declined')} label="Open" tone="neutral" {...tile('open')} />
            <StatTile value={count('waiting_approval', 'waiting_ca', 'needs_retry')} label="Waiting on you" tone="warning" strong {...tile('you')} />
            <StatTile value={count('waiting_reply', 'waiting_supplier')} label="Waiting on others" tone="accent" {...tile('others')} />
            <StatTile value={count('resolved', 'declined')} label="Resolved" tone="success" {...tile('done')} />
          </div>
          </Readiness>
          <CaseQueue cases={cases} selectedId={selectedId} onSelect={setSelectedId} loading={!data} group={group} onGroup={setGroup} />
          <div id="bill-photo" className="scroll-mt-20"><BillUpload busy={busy} act={act} onOpen={setSelectedId} /></div>
          <div id="read-back" className="scroll-mt-20"><ReadBack busy={busy} act={act} demo={demo} /></div>
        </section>
        {/* the panel's bottom (where the action buttons pin) stays on screen both at the top of the page and once stuck */}
        <section style={guide === null ? { '--stick': `${headerH + 16}px` } : undefined}
                 className={`card p-5 space-y-5 self-start min-[900px]:sticky min-[900px]:overflow-y-auto ${guide === null ? 'min-[900px]:top-[var(--stick)] min-[900px]:max-h-[min(calc(100vh-var(--stick)-1rem),calc(100vh-13rem))]'
          : 'min-[900px]:top-28 min-[900px]:max-h-[calc(100vh-8rem)]' /* below the demo guide strip */}`} aria-label="Case detail">
          {detail
            ? <CaseDetail key={detail.case_id} detail={detail} busy={busy} channel={data?.channel} demo={demo}
                          onApprove={(approve, sha256) => on('approve')({ approve, sha256 })}
                          onDecide={on('decide')} onRetry={() => on('retry')()} />
            : <div className="flex flex-col items-center gap-3 py-10 text-center text-gray-500">
                <span aria-hidden="true" className="grid h-12 w-12 place-items-center rounded-full bg-accent-100 text-accent-700"><MousePointerClick className="w-6 h-6" /></span>
                <p className="text-base font-medium">Select a case to see what it is waiting for.</p>
              </div>}
          <DemoControls detail={detail} busy={busy} demo={demo}
                        onDay={() => on('day')({ run: data?.run })} onReply={(text) => on('reply')({ text, run: data?.run })}
                        onReset={() => window.confirm('Start every case over?') && act(async () => { await post('/api/reset'); setDetail(null); setSelectedId(null); })} />
        </section>
        </div>
      </main>
    </Shell>
  );
}

const pill = 'inline-flex whitespace-nowrap items-center gap-1.5 rounded-lg border border-line-strong bg-panel px-3 py-1.5 text-sm font-semibold text-ink hover:bg-gray-50 disabled:opacity-50';

// The frame every screen shares (Ledger): a top bar, a left menu, then the page. Below 1440 px the menu shows icons only, so a 1280 px projector keeps the room for the cases.
function Shell({ top, nav, banner, headerRef, sticky = true, children }) {
  return (
    <div className="min-h-screen flex flex-col">
      {banner}
      <header ref={headerRef} className={`no-print border-b border-line bg-panel px-4 py-2.5 flex flex-wrap items-center gap-x-4 gap-y-2 ${sticky ? 'min-[900px]:sticky min-[900px]:top-0 z-30' : ''}`}>
        <div className="flex items-center gap-2.5">
          <span aria-hidden="true" className="grid h-8 w-8 place-items-center rounded-md bg-accent-600 text-base font-bold text-white">V</span>
          <h1 className="text-lg font-semibold text-ink whitespace-nowrap">Vouchsafe <span className="font-normal text-ink-muted">CA workspace</span></h1>
        </div>
        {top}
      </header>
      <div className="flex flex-1">
        <nav aria-label="Main" className="no-print shrink-0 w-14 min-[1440px]:w-56 border-r border-line bg-panel px-2 py-4">
          {/* stays in view while the page scrolls; 5rem clears the sticky top bar or the demo guide strip */}
          <div className="sticky top-20 space-y-0.5">{nav}</div>
        </nav>
        <div className="min-w-0 flex-1">{children}</div>
      </div>
    </div>
  );
}

function NavItem({ icon: Icon, label, active = false, onClick, href }) {
  const Tag = href ? 'a' : 'button';
  return (
    <Tag {...(href ? { href } : { type: 'button', onClick })} title={label} aria-current={active ? 'page' : undefined}
         className={`flex w-full items-center justify-center min-[1440px]:justify-start gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors duration-150 ${active
           ? 'bg-accent-50 text-accent-800 shadow-[inset_3px_0_0_var(--color-accent-600)]' : 'text-ink-muted hover:bg-gray-100 hover:text-ink'}`}>
      <Icon aria-hidden="true" className="h-4 w-4 shrink-0" /><span className="sr-only min-[1440px]:not-sr-only truncate">{label}</span>
    </Tag>
  );
}

const RailLabel = ({ children }) => (
  <p className="pt-5 pb-1 px-3 text-xs font-semibold text-ink-muted"><span className="sr-only min-[1440px]:not-sr-only">{children}</span></p>
);

// The demo's sample clients: only the first is open; the others show what a CA's list looks like.
const RailClient = ({ name, active }) => (
  <div title={name} aria-current={active ? 'true' : undefined}
       className={`flex items-center justify-center min-[1440px]:justify-start gap-3 rounded-md px-3 py-2 text-sm ${active ? 'font-semibold text-ink' : 'text-ink-muted'}`}>
    <Store aria-hidden="true" className="h-4 w-4 shrink-0" /><span className="sr-only min-[1440px]:not-sr-only leading-snug">{name}</span>
  </div>
);

const ModeBadge = ({ children }) => (
  <span className="rounded-md border border-line bg-page px-2.5 py-1 text-xs font-semibold text-ink-muted whitespace-nowrap">{children}</span>
);

function ClientSwitcher({ account }) {
  return (
    <div className="flex items-center gap-2 border-l border-line pl-4 text-sm text-ink-muted">
      <label htmlFor="client-pick">Client:</label>
      <select id="client-pick" className="form-input-base py-1.5 font-semibold text-ink" value={account.clientId ?? ''}
              onChange={(e) => account.onSwitch(Number(e.target.value))}>
        {account.clientId == null && <option value="" disabled>Choose a client</option>}
        {account.clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
    </div>
  );
}

// Real mode: the signed-in CA's top bar (client, then who is signed in) and menu (this client's pages, then clients).
function AccountTop({ account, children }) {
  return (
    <>
      {account.clients.length > 0 && <ClientSwitcher account={account} />}
      <div className="ml-auto flex items-center gap-3">
        {children}
        <span className="hidden sm:inline text-sm text-ink-muted">{account.me.name}</span>
        <button type="button" className={pill} onClick={account.onSignOut}><LogOut className="w-4 h-4" />Sign out</button>
      </div>
    </>
  );
}

function AccountNav({ account }) {
  const c = account.client, view = account.view;
  return (
    <>
      {c && <NavItem icon={ListChecks} label="Cases" active={view === null} onClick={account.onCases} />}
      {c?.kind === 'client' && <NavItem icon={FolderUp} label="Files" active={view === 'files'} onClick={account.onFiles} />}
      {c?.ready && <NavItem icon={Users} label="People" active={view === 'people'} onClick={account.onPeople} />}
      <RailLabel>Clients</RailLabel>
      <NavItem icon={Plus} label="Add client" active={view === 'add'} onClick={account.onAddClient} />
      <NavItem icon={FlaskConical} label="Sample client" onClick={account.onAddSample} />
    </>
  );
}

const lastClient = { // per-browser convenience only: which client was open last
  get: () => { try { return Number(localStorage.getItem('vs-client')) || null; } catch { return null; } },
  set: (id) => { try { localStorage.setItem('vs-client', String(id)); } catch { /* private window */ } },
};

// Demo mode opens the sample workspace straight away; real mode needs a signed-in CA and one of their clients.
export default function App() {
  const [mode, setMode] = useState(null);
  const [me, setMe] = useState(undefined);  // undefined: still checking; null: signed out
  const [clients, setClients] = useState([]);
  const [clientId, setClientId] = useState(null);
  const [view, setView] = useState(null);   // null: the client's cases; 'add': new client; 'files': its uploads
  const [version, setVersion] = useState(0); // new files restart the client's workspace on the server
  const [error, setError] = useState(null);

  const choose = (id, list = clients) => {
    setWorkspace(id); lastClient.set(id); setClientId(id);
    setView(list.find((c) => c.id === id)?.ready === false ? 'files' : null);
  };
  const load = async () => {
    try {
      const m = (await getMode()).mode;
      setMode(m);
      if (m !== 'real') return;
      const u = await getMe().catch((e) => { if (e.status === 401) return null; throw e; });
      setMe(u);
      if (!u) return;
      const cs = await getMyClients();
      setClients(cs);
      if (cs.length) choose(cs.some((c) => c.id === lastClient.get()) ? lastClient.get() : cs[0].id, cs);
    } catch (e) {
      setError(e.message);
    }
  };
  useEffect(() => { load(); }, []);  // eslint-disable-line react-hooks/exhaustive-deps

  const signedOut = () => { setWorkspace(null); setClientId(null); setClients([]); setView(null); setMe(null); };
  const added = (c) => { const list = [...clients.filter((x) => x.id !== c.id), c]; setClients(list); choose(c.id, list); };
  const account = me && {
    me, clients, clientId, client: clients.find((c) => c.id === clientId), view,
    onCases: () => setView(null),
    onSwitch: (id) => choose(id), onSignedOut: signedOut,
    onSignOut: () => signOut().finally(signedOut),
    onAddClient: () => setView('add'),
    onFiles: () => setView('files'),
    onPeople: () => setView('people'),
    onAddSample: async () => { try { added(await addSampleClient()); } catch (e) { setError(e.message); } },
  };

  if (error) return <p role="alert" className="p-6 text-red-700">{error}</p>;
  if (mode === null || (mode === 'real' && me === undefined)) return <p className="p-6 text-gray-500">Loading…</p>;
  if (mode !== 'real') return <Workspace />;
  if (!me) return <SignIn onDone={load} />;
  const page = (body) => <Shell top={<AccountTop account={account} />} nav={<AccountNav account={account} />}>{body}</Shell>;
  if (view === 'add') return page(
    <AddClient onAdded={added} onCancel={() => (clientId == null ? setView(null) : choose(clientId))} />
  );
  if (clientId == null) return page(
    <>
      <main className="px-6 py-16 flex justify-center">
        <div className="card max-w-md p-6 space-y-4 text-center">
          <h2 className="text-xl font-semibold text-ink">Welcome, {me.name}</h2>
          <p className="text-sm text-gray-600">Add your first client: their GSTIN, then their GSTR-2B and purchase register. Or try every step on the sample client first.</p>
          <div className="flex justify-center gap-2">
            <button type="button" className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-hover"
                    onClick={account.onAddClient}><Plus className="w-4 h-4" />Add a client</button>
            <button type="button" className={pill} onClick={account.onAddSample}><Plus className="w-4 h-4" />Sample client</button>
          </div>
        </div>
      </main>
    </>
  );
  if (view === 'people') return page(
    <>
      <People client={account.client} />
      <p className="text-center"><button type="button" className={pill} onClick={() => setView(null)}>Back to the cases</button></p>
    </>
  );
  if (view === 'files') return page(
    <>
      <ClientFiles client={account.client}
                   onChanged={(c) => { setClients(clients.map((x) => (x.id === c.id ? { ...x, ...c } : x))); setVersion(version + 1); }}
                   onOpen={() => setView(null)} />
    </>
  );
  return <Workspace key={`${clientId}-${version}`} account={account} />;
}
