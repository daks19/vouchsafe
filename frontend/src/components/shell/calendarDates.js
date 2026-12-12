// one entry per date and form: this client's own rows, plus how many other clients share a GSTR-3B date
export function merge(mine, practice) {
  const out = (mine?.rows ?? []).map((r) => ({ date: r.due, days: r.days_left, what: `${r.form} for ${r.period}`, who: mine.client, href: r.form === 'GSTR-3B' ? '#gstr3b' : '#deadlines' }));
  for (const d of practice ?? []) {
    const others = d.clients.filter((c) => c !== mine?.client);
    if (others.length) out.push({ date: d.date, days: d.days_left, what: 'GSTR-3B', who: others.length === 1 ? others[0] : `${others.length} other clients`, href: '#portfolio' });
  }
  return out.sort((a, b) => a.date.localeCompare(b.date) || a.what.localeCompare(b.what));
}
