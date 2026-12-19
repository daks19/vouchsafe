import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import PageError from './components/shell/PageError';
import { Plus } from 'lucide-react';
import { ClientSwitcher, pill } from './components/shell/AccountBar';
import { addSampleClient, getMe, getMode, getMyClients, setWorkspace, signOut, startDemo, whenSignedOut } from './api';
import SignIn from './components/landing/SignIn';
import Tour from './components/landing/Tour';
import { AddClient, ClientFiles } from './components/clients/ClientSetup';
import People from './components/clients/People';
import { caseFromHash, useHash } from './pages/work/Today';
import Shell from './components/shell/Shell';
import { PAGES } from './pages';
import { routeFor, splitHash } from './route';

// The work screens are a separate download: the landing page does not need them, and the page asks for them once idle.
const loadWorkspace = () => import('./Workspace');
const Workspace = lazy(loadWorkspace);
const Loading = ({ children }) => <PageError><Suspense fallback={<p role="status" className="p-6 text-sm text-gray-600">Loading the page…</p>}>{children}</Suspense></PageError>;

// index.html drew the landing's top before any script, so the server opens on the landing: keep it, don't flash "Loading…".
const painted = typeof document !== 'undefined' && !!document.getElementById('first-paint');

const lastClient = { // per-browser convenience only: which client was open last
  get: () => { try { return Number(localStorage.getItem('vs-client')) || null; } catch { return null; } },
  set: (id) => { try { localStorage.setItem('vs-client', String(id)); } catch { /* private window */ } },
};

// The client's own actions on real-mode pages that aren't its workspace (adding a client, its files); the brand, the
// client picker and the account are in the app's header.
function Bar({ account }) {
  return <div className="border-b border-gray-200 bg-white px-6 py-3"><ClientSwitcher account={account} /></div>;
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
  const [own, setOwn] = useState(false);  // a local demo (--only) that takes the visitor's own client
  const hash = useHash();  // '#today', or '#case/<client>/<case>' from the Today page

  const choose = (id, list = clients) => {
    setWorkspace(id); lastClient.set(id); setClientId(id);
    setView(list.find((c) => c.id === id)?.ready === false ? 'files' : null);
  };
  const load = async () => {
    try {
      const got = await getMode();
      const m = got.mode;
      setMode(m); setSample(Boolean(got.sample)); setOwn(Boolean(got.own));
      if (m !== 'real') return;
      let u = await getMe().catch((e) => { if (e.status === 401) return null; throw e; });
      if (!u && got.sample) { await startDemo(); u = await getMe(); }  // no sign-in: this visitor's own practice
      setMe(u);
      if (!u) return;
      const cs = await getMyClients();
      setClients(cs);
      // a shop owner's account opens on the shop's own screen; a CA keeps the page asked for
      if (cs.length && cs.every((c) => c.role === 'owner') && ['', '#today'].includes(window.location.hash)) window.location.hash = 'owner';
      const requested = Number(splitHash(window.location.hash).params.get('client'));
      const want = caseFromHash()?.client ?? (requested || lastClient.get());
      if (cs.length) choose(cs.some((c) => c.id === want) ? want : cs[0].id, cs);
    } catch (e) {
      setError(e.message);
    }
  };
  useEffect(() => { load(); }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const t = setTimeout(loadWorkspace, 3000); return () => clearTimeout(t); }, []);  // after the first screen, before the first click
  // choosing a page in the menu leaves the add-client, files and people screens
  const shown = useRef(hash);
  useEffect(() => { if (shown.current !== hash) { shown.current = hash; setView(null); } }, [hash]);
  useEffect(() => {  // a case link, or a page link with ?client= (Today's return pack per client), switches client
    const asked = caseFromHash()?.client ?? Number(splitHash(hash).params.get('client') ?? NaN);
    if (clients.some((x) => x.id === asked) && asked !== clientId) choose(asked);
  }, [hash, clients]);  // eslint-disable-line react-hooks/exhaustive-deps

  const signedOut = () => { setWorkspace(null); setClientId(null); setClients([]); setView(null); setMe(null); };
  const added = (c) => {
    const list = [...clients.filter((x) => x.id !== c.id), c];
    setClients(list);
    // Leave the previous case link so it cannot reselect the old client on upload.
    if (c.id !== clientId) window.location.hash = `cases?client=${c.id}`;
    else choose(c.id, list);
  };
  const account = me && {
    sample, own, me, clients, clientId, client: clients.find((c) => c.id === clientId),
    onSwitch: (id) => {
      const { path, params } = splitHash(hash);
      const page = routeFor(hash, true);
      if (page === 'today' || page === 'portfolio') { choose(id); return; }
      if (path === page) {
        params.delete('row');
        params.delete('case');
        params.delete('focus');
        params.set('client', id);
        window.location.hash = `${page}?${params}`;
      } else {
        window.location.hash = `${page}?client=${id}`;
      }
    },
    onSignedOut: sample ? () => window.location.reload() : signedOut,  // a dropped practice copy: start a fresh one
    onSignOut: () => signOut().finally(sample ? () => { window.location.hash = ''; window.location.reload(); } : signedOut),  // the demo goes back to its front page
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
  if (((mode === null && painted) || (mode === 'real' && sample && me === undefined)) && landing) return <Tour clients={clients} />;
  if (mode === null || (mode === 'real' && me === undefined)) return <p className="p-6 text-gray-500">Loading…</p>;
  if (real && !me) return <SignIn onDone={() => { window.location.hash = 'today'; load(); }} />;
  if (landing) return <Tour clients={clients} />;
  if (sample && me && !me.demo_in) return <SignIn demo onDone={() => { if (splitHash(window.location.hash).path !== 'quick') window.location.hash = 'today'; load(); }} />;  // the demo's pages open after its login
  const shell = (children, current = page?.path ?? 'cases') => <Shell pages={pages} current={current} account={account}>{children}</Shell>;
  if (page?.component) return shell(
    <PageError key={page.path}>
      <Suspense fallback={<p role="status" className="p-6 text-sm text-gray-600">Loading the page…</p>}>
        <page.component key={clientId} demo={!real || sample} />
      </Suspense>
    </PageError>);  // another client: fresh data; another page: a fresh chance to load
  if (!real) return shell(<Loading><Workspace /></Loading>);
  if (view === 'add') return shell(
    <><Bar account={account} /><AddClient demo={sample} onAdded={added} onCancel={() => (clientId == null ? setView(null) : choose(clientId))} /></>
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
  return shell(<Loading><Workspace key={`${clientId}-${version}`} account={account} /></Loading>);
}
