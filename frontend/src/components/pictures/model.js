// What each picture shows, worked out from the server's data. No React here: node --test imports it.
export const TONE = { ready: 'success', as_filed: 'info', not_reported: 'warning', amount_differs: 'warning',
  cancelled: 'danger', duplicates: 'neutral', portal_only: 'danger', later: 'info' };

// /api/reconcile `itc` -> one picture line per kind that has bills and a figure, in the server's order
export const flowLines = (itc) => itc.filter((l) => l.bills > 0 && l.gst != null)
  .map((l) => ({ kind: l.kind, label: l.line, why: l.why, bills: l.bills, gst: l.gst, tone: TONE[l.kind] ?? 'neutral' }));

// bar lengths only, as percentages; the figures shown are always the server's strings
export const widths = (values) => {
  const n = values.map((v) => Number(v) || 0);
  const sum = n.reduce((a, b) => a + b, 0);
  return n.map((x) => (sum > 0 ? (x / sum) * 100 : 0));
};

// GSTR-3B Table 4 code -> [what it means, who fills it when we have nothing]
export const PLAIN_3B = {
  '4(A)(1)': ['Credit on imported goods', 'Your CA adds it on the portal if the shop imported goods.'],
  '4(A)(2)': ['Credit on imported services', 'Your CA adds it on the portal if the shop imported services.'],
  '4(A)(3)': ['Credit where the shop paid the tax itself (reverse charge)', 'Your CA adds it on the portal if it applies.'],
  '4(A)(4)': ['Credit passed on by a head office (ISD)', 'Your CA adds it on the portal if it applies.'],
  '4(A)(5)': ["Credit you can claim on this month's bills", 'No bill is ready to claim yet.'],
  '4(B)(1)': ['Credit to give back: blocked items and shared use', 'Your CA works this out on the portal.'],
  '4(B)(2)': ['Credit to give back: other reasons, like a supplier who did not pay', 'Your CA works this out on the portal.'],
  '4(C)': ['Credit left after giving back', 'Filled once the lines above are.'],
  '4(D)(1)': ['Credit given back earlier, claimed again now', 'Your CA adds it on the portal if it applies.'],
  '4(D)(2)': ['Credit you cannot claim (time limit, place of supply)', 'Your CA adds it on the portal if it applies.'],
};

export const plainLine = (row) => {
  const [meaning, ifEmpty] = PLAIN_3B[row.code] ?? [row.label, row.source];
  return { code: row.code, meaning, filled: row.total != null, ifEmpty };
};

export const WINDOW_DAYS = 45;

// due dates from today to `days` ahead, soonest first; `at` is the place along the line, 0 to 1
export const stripPoints = (rows, days = WINDOW_DAYS) => rows
  .filter((r) => r.days_left >= 0 && r.days_left <= days)
  .sort((a, b) => a.days_left - b.days_left)
  .map((r) => ({ date: r.date, label: r.label, days_left: r.days_left, at: r.days_left / days }));

export const LOOK_KEY = 'vs-look';
// even reading localStorage can throw (private window), so it is read inside the try
export const getLook = (storage) => {
  try { return (storage ?? globalThis.localStorage).getItem(LOOK_KEY) === 'charts' ? 'charts' : 'plain'; } catch { return 'plain'; }
};
export const setLook = (look, storage) => {
  try { (storage ?? globalThis.localStorage).setItem(LOOK_KEY, look); } catch { /* private window: the choice is not kept */ }
};
