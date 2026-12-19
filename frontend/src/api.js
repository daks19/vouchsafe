// The dashboard API (src/gstagent/dashboard.py; in real mode behind src/gstagent/workspaces.py).
// Case ids contain "|" and "/", so they are always encoded.
const id = (caseId) => encodeURIComponent(caseId);

// Real mode: a client's workspace lives at /api/w/<client id>/...; account calls stay at /api/.
let workspace = null;
let client = 0;  // the demo's only client is 0
export const setWorkspace = (clientId) => { workspace = clientId == null ? null : `/api/w/${clientId}`; client = clientId ?? 0; };
export const clientOnScreen = () => client;  // real mode: the client id the workspace calls go to
export const tabsKey = () => `vs-tabs-${workspace ?? 'demo'}`;  // each client keeps its own open tabs
export const caseHref = (caseId) => `#case/${client}/${id(caseId)}`;  // a case of the client on screen
export function clientPageHref(page, params = {}) {
  const query = new URLSearchParams(client ? { client, ...params } : params).toString();
  return `#${page}${query ? `?${query}` : ''}`;
}
export const route = (path) => (workspace && !/^\/api\/(auth|me|mode|clients|portfolio|today|demo|team)\b/.test(path) ? workspace + path.slice(4) : path);

// A data call answered "signed out": the session or demo practice is gone. App decides what happens next.
let onSignedOut = null;
export const whenSignedOut = (f) => { onSignedOut = f; };

export async function call(path, options) {
  const r = await fetch(route(path), options).catch(() => { throw new Error('Could not reach Vouchsafe. Check your connection, then look at the case before trying again.'); });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) {
    const e = new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${r.status})`);
    e.status = r.status;
    if (r.status === 401 && !/^\/api\/(me|auth|mode|demo)\b/.test(path)) onSignedOut?.();
    throw e;
  }
  return body;
}

export const post = (path, body) =>
  call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) });

// accounts (real mode)
export const getMode = () => call('/api/mode');
export const getTeam = () => call('/api/team');
export const removeMember = (email) => call(`/api/team/${encodeURIComponent(email)}`, { method: 'DELETE' });
export const getMe = () => call('/api/me');
export const signIn = (email, password) => post('/api/auth/signin', { email, password });
export const signUp = (email, name, password, code) => post('/api/auth/signup', { email, name, password, code });
export const signOut = () => post('/api/auth/signout');
export const getMyClients = () => call('/api/clients');
// the public demo: a private copy of the sample practice per visitor
export const startDemo = () => post('/api/demo/start');
export const resetPractice = () => post('/api/demo/reset');
export const addSampleClient = () => post('/api/clients/sample');
export const addClient = (client) => post('/api/clients', client);
export const getPeople = (clientId) => call(`/api/clients/${clientId}/people`);
export const unlinkPerson = (clientId, person) =>
  call(`/api/clients/${clientId}/people/${encodeURIComponent(person)}`, { method: 'DELETE' });
export const reportCancelled = (clientId, body) => post(`/api/clients/${clientId}/cancelled`, body);
export const uploadClientFile = (clientId, kind, file, preview = false) =>
  call(`/api/clients/${clientId}/${kind}${preview ? '?preview=1' : ''}`, { method: 'PUT', headers: { 'Content-Type': 'application/octet-stream' }, body: file });

export const getPortfolio = () => call('/api/portfolio');
export const getToday = () => call('/api/today');  // across every client

// one client's workspace
export const getCases = () => call('/api/cases');
export const getClients = () => call('/api/clients');
export const getCase = (caseId) => call(`/api/cases/${id(caseId)}`);
export const guardTest = (caseId) => call(`/api/cases/${id(caseId)}/guard-test`);
export const caseAction = (caseId, action, body) => post(`/api/cases/${id(caseId)}/${action}`, body);
export const uploadBill = (file, { recordedSample = false } = {}) => call(
  recordedSample ? '/api/bills?recorded_sample=true' : '/api/bills',
  { method: 'POST', headers: { 'Content-Type': file.type, 'X-Filename': encodeURIComponent(file.name ?? '') }, body: file },
);
export const uploadNotice = (file) => call('/api/notices', { method: 'POST', headers: { 'Content-Type': file.type, 'X-Filename': encodeURIComponent(file.name ?? '') }, body: file });
export const transcribe = (blob) => call('/api/transcribe', { method: 'POST', headers: { 'Content-Type': blob.type }, body: blob });
export const getReadback = () => call('/api/readback');
export const getImsList = () => call('/api/ims-list');
export const getProof = () => call('/api/proof');
export const getSamples = () => call('/api/demo/samples');
export const getStress = (caseId) => call(`/api/stress/${id(caseId)}`);  // demo only: the faults that fit the case now
export const pressStress = (caseId, fault) => post(`/api/stress/${id(caseId)}`, { fault });
export const getBills = () => call('/api/demo/bills');
export const getBillRead = () => call('/api/demo/bill-read');
export const getCosts = () => call('/api/costs');
export const getOwner = (lang) => call(lang ? `/api/owner?lang=${lang}` : '/api/owner');
export const ownerAudio = (card, lang) => route(`/api/owner/speak?card=${id(card)}&lang=${lang}`);
export const getHistory = (caseId) => call(`/api/cases/${id(caseId)}/history`);
export const confirmReadback = (sha256) => post('/api/readback/confirm', { sha256 });
export const sendNote = (lang, sha256) => post('/api/owner/note', { lang, sha256 });
export const sendReadback = (sha256) => post('/api/readback/send', { sha256 });
