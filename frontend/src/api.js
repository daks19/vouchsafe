// The dashboard API (src/gstagent/dashboard.py). Case ids contain "|" and "/", so they are always encoded.
const id = (caseId) => encodeURIComponent(caseId);

async function call(path, options) {
  const r = await fetch(path, options);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${r.status})`);
  return body;
}

export const getCases = () => call('/api/cases');
export const getClients = () => call('/api/clients');
export const getCase = (caseId) => call(`/api/cases/${id(caseId)}`);
export const guardTest = (caseId) => call(`/api/cases/${id(caseId)}/guard-test`);
export const post = (path, body) =>
  call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) });
export const caseAction = (caseId, action, body) => post(`/api/cases/${id(caseId)}/${action}`, body);
export const uploadBill = (file) => call('/api/bills', { method: 'POST', headers: { 'Content-Type': file.type }, body: file });
export const getReadback = () => call('/api/readback');
export const confirmReadback = (sha256) => post('/api/readback/confirm', { sha256 });
export const sendReadback = (sha256) => post('/api/readback/send', { sha256 });
