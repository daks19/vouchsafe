# GST in pictures: money flow, plain GSTR-3B, deadline strip

Status: approved by Dakshan, 11 Dec 2026.

## Why

Someone new to GST (a CA's junior, a first-time visitor to the demo) should understand three things in seconds,
from a picture rather than a table: where this month's GST goes, what the GSTR-3B draft says in plain words, and
which dates are coming. The tables stay; the pictures go above them.

## Goals

1. **Where the GST goes** on Return pack: each line the server already returns in `/api/reconcile` `itc`
   (ready, as filed, held back by reason, entered twice, on the portal only, later) as a labelled bar with its ₹
   figure, bill count and plain reason. The server adds one `gst` figure per line, so the browser never picks or
   adds money. (Reconciliation's summary band already shows ready, held back and portal-only, so no second copy.)
2. **GSTR-3B in plain words** on GSTR-3B draft: each Table 4 line leads with what it means ("Credit you can
   claim"), shows ✓ with its figure or "not here" with who enters it, the form code small beside it.
3. **Deadline strip** on Deadlines (full) and Today's GSTR-3B card (compact): the next 45 days as a line, today
   marked, each due date a dot labelled with the form and, on Today, the number of clients.
4. **Two looks, switchable, to compare**: *Plain* (page elements in the app's paper style) and *Charts*
   (a chart library: the money as a flow diagram, GSTR-3B lines as bars, deadlines as a timeline). A choice in
   Settings, kept in the browser, flips every picture at once. After the comparison the losing look is deleted.

## Non-goals

- No new figures or sums in the browser. Every ₹ figure is a server string shown as is; bar lengths are only
  proportions for display.
- No change to the tables, the API or the Owner view. No new pages.
- No picture without its sentence: each one states its point in one line of real text.

## Anti-goals (a failure even if it works)

- A picture that needs a legend to understand, or puts the form code before the meaning.
- Labels drawn only inside graphics, so a screen reader or an automated reader sees nothing.
- The first download growing for people who never pick *Charts*.

## Constraints

- Money stays as server Decimal strings, formatted by `money()`; dates by `dmy()`.
- Every label, figure and date is real text in the page (charts: also an `aria-label` sentence and a visually
  hidden list of the same figures).
- Works at 390 px wide (no sideways scroll), in print, and with reduced motion.
- The chart library loads only when *Charts* is chosen (`import()` inside the Charts components), so the main
  bundle does not grow.
- Plain, short wording; every language rule in AGENTS.md still holds (these are CA screens, in English).

## Approaches

- **A. Plain page elements** (bars and dots built like the summary band's split bar). Readable as text,
  no new dependency, prints, works on a phone; looks like a well-made report rather than a dashboard.
- **B. A chart library** (Recharts): animated SVG charts, a dashboard look, about 100 kB more when loaded;
  labels sit inside SVG.
- **C. A hand-drawn flow diagram** for the money: striking on a big screen, harder for a newcomer, cramped on a
  phone. Recharts' Sankey covers this inside B.

**Picked:** build A and B (with C as B's money picture) behind one switch, compare on the real pages, keep one.
Claude's recommendation is A.

## Decided

- Default look: *Plain*. Switch: Settings, "Picture style: Plain / Charts", stored in `localStorage`
  (`vs-look`). Both looks read the same data and render the same sentence.
- Components in `frontend/src/components/pictures/`: `MoneyFlow`, `PlainGstr3b`, `DeadlineStrip`, each with a
  `compact` prop, each picking its Plain or Charts body by the stored look.
- Plain names for the money buckets and held-back reasons come from one map in that folder (reuse the words
  `credit.py` and Reconciliation already use where they exist).
- GSTR-3B plain names: one map from form code to meaning, covering every `table4` code the server returns; a code
  missing from the map falls back to the server's own label.

## Left to the builder

Exact colours (use the existing tones: success, warning, danger, info, neutral), spacing, and how the Charts
look styles the library to fit the paper theme.
