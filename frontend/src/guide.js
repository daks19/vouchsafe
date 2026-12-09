// The demo guide's cases, picked from Today across the practice: no case is fixed in the code, and each workflow is
// shown on a different client where it can be. `lang`: the stage's language; W1's question goes to the phone-holder,
// so W1 prefers a client served in it.
export function pickCases(today, lang) {
  const rows = [...(today.needs_you ?? []), ...(today.waiting ?? [])];
  const used = new Set();
  const pick = (ok) => {
    const x = rows.find((r) => ok(r) && !used.has(r.client_id)) ?? rows.find(ok);
    if (x) used.add(x.client_id);
    return x;
  };
  const differs = (r) => r.workflow === 'W2' && /different amount/.test(r.reason);
  const out = {
    W1: pick((r) => r.workflow === 'W1' && r.status === 'waiting_approval' && r.language === lang)
      ?? pick((r) => r.workflow === 'W1' && r.status === 'waiting_approval'),
    W2: pick((r) => r.workflow === 'W2' && r.status === 'waiting_approval' && !differs(r)),
    W3: pick((r) => r.workflow === 'W3' && r.status === 'waiting_ca') ?? pick((r) => r.workflow === 'W3'),
    diff: rows.find(differs),
  };
  return Object.fromEntries(Object.entries(out).filter(([, v]) => v));
}
