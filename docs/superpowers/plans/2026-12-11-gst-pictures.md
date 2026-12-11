# GST in Pictures Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Three pictures for someone new to GST (where the month's GST goes, GSTR-3B in plain words, a deadline
strip), each in two switchable looks (Plain and Charts) so Dakshan can compare and keep one.

**Architecture:** The server adds one `gst` figure to each Return pack line. A pure module
(`components/pictures/model.js`, tested with `node --test`) turns server data into picture rows. Each picture is a
React component with a Plain body (Tailwind elements) and a lazily loaded Charts body (Recharts); a stored choice
(`localStorage` key `vs-look`) picks the body, set from Settings.

**Tech Stack:** FastAPI + pytest (server); React 19, Tailwind 4, Vite 8, `node --test` (frontend); Recharts 3
(Charts look only, loaded on demand).

**Spec:** `docs/superpowers/specs/2026-12-11-gst-pictures-design.md`

## Global Constraints

- Every ₹ figure is a server Decimal string, shown through `money()` from `frontend/src/pages/shared.jsx`. The
  browser never adds, subtracts or picks between money fields. `Number(...)` is allowed only for bar lengths.
- Every label, figure and date is real text in the page. Charts bodies also carry `aria-label` (the picture's
  sentence) on a `<figure>` and a `sr-only` list of the same figures.
- No sideways scroll at 390 px; prints; reduced motion respected (Recharts: `isAnimationActive={false}` when
  `matchMedia('(prefers-reduced-motion: reduce)').matches`).
- Recharts must not enter the main bundle: Charts bodies are imported only through `React.lazy`.
- Plain, short wording. No AI attribution in commits. No mention of other products in
  code, commits or docs.
- Tests run offline: `uv run pytest -q`, `cd frontend && npm test`, `cd frontend && npm run build`.
- Stage files by name or `git add -u`, never `git add -A`. Do not push; Dakshan compares the looks locally first.

## Review Focus

1. A client with only "Ready to claim" (no held-back lines) → the money picture shows one full-width line, no empty
   bars, no `NaN` widths. Pinned by `widths` tests in Task 2.
2. A client with no bills at all → no picture (no zero-width bar, no "₹0" rows); the page's own empty state shows.
   Pinned by `flowLines` and `widths` all-zero tests in Task 2.
3. Every deadline past or beyond 45 days → the strip says "No due dates in the next 45 days." Pinned by the
   `stripPoints` empty test in Task 2.
4. Charts chosen but its file fails to load (offline after an update) → the Plain body shows, the page does not
   crash. Pinned by the lazy-import `.catch` in Task 5, checked by hand in Task 5 Step 6.
5. A GSTR-3B code the plain-names map lacks, or `localStorage` unavailable (private window) → the server's own label;
   the Plain look. Pinned by `plainLine` and `getLook` tests in Task 2.

---

### Task 1: One `gst` figure per Return pack line (server)

**Files:**
- Modify: `src/gstagent/reconcile_api.py` (`itc_table`, around lines 106–120)
- Test: `tests/test_data_pages.py`

**Interfaces:**
- Produces: every item of `/api/reconcile` → `itc[]` gains `"gst"`: the Decimal (sent as text) the picture shows
  for that line. `ready` → its `book_gst`; `as_filed` → the claimable amount (`b["as_filed"]["gst"]`);
  `not_reported`, `amount_differs`, `cancelled`, `portal_only`, `later` → its `held` total; `duplicates` → its
  `book_gst` (shown, never claimed).

- [ ] **Step 1: Write the failing test** in `tests/test_data_pages.py`:

```python
def test_each_return_pack_line_carries_the_figure_the_money_page_counts():
    with TestClient(dashboard.make_app()) as c:
        k = {x["kind"]: x for x in c.get("/api/reconcile").json()["itc"]}
        m = c.get("/api/money").json()
        assert k["ready"]["gst"] == m["ready"]["gst"]
        assert k["as_filed"]["gst"] == m["as_filed"]["gst"]
        held = sum(Decimal(k[x]["gst"]) for x in ("not_reported", "amount_differs", "cancelled"))
        assert held == Decimal(m["held"]["gst"])
        assert k["portal_only"]["gst"] == m["portal_only"]["gst"]
        assert k["duplicates"]["gst"] == k["duplicates"]["book_gst"]
```

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/test_data_pages.py::test_each_return_pack_line_carries_the_figure_the_money_page_counts -q`
Expected: FAIL with `KeyError: 'gst'`.

- [ ] **Step 3: Add `"gst"` in `itc_table`.** Set it inside `line()` from `held` (or `book_gst` when `held=False`),
  then override for `as_filed` with `b["as_filed"]["gst"]` where that line is built. Keep it a `Decimal`.

- [ ] **Step 4: Run the test, then the whole file**

Run: `uv run pytest tests/test_data_pages.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/gstagent/reconcile_api.py tests/test_data_pages.py
git commit -m "Give each Return pack line the one figure it counts"
```

---

### Task 2: The picture model (pure, tested)

**Files:**
- Create: `frontend/src/components/pictures/model.js` (no React, no JSX: `node --test` imports it)
- Test: `frontend/src/pictures.test.mjs` (same style as `src/route.test.mjs`: plain `assert`, ends with `console.log('pictures ok')`)

**Interfaces:**
- Consumes: Task 1's `itc[].gst`.
- Produces (all named exports of `model.js`):
  - `TONE: { [kind]: 'success'|'info'|'warning'|'danger'|'neutral' }` — `ready` success, `as_filed` info,
    `not_reported` warning, `amount_differs` warning, `cancelled` danger, `duplicates` neutral, `portal_only` danger,
    `later` info.
  - `flowLines(itc: object[]) -> {kind, label, why, bills, gst, tone}[]` — server order kept; `label` = `line`,
    lines with `bills === 0` or `gst == null` dropped.
  - `widths(values: (string|null)[]) -> number[]` — percentages (0–100) for bar lengths; `null`/`'0'` → 0; all
    zero → all 0; never `NaN`.
  - `PLAIN_3B: { [code]: [meaning, ifEmpty] }` for the ten Table 4 codes (below).
  - `plainLine(row) -> {code, meaning, filled, ifEmpty}` — `filled` is `row.total != null`; unknown code → `meaning`
    = `row.label`, `ifEmpty` = `row.source`.
  - `WINDOW_DAYS = 45`.
  - `stripPoints(rows: {date, days_left, label}[], days = WINDOW_DAYS) -> {date, label, days_left, at}[]` — keeps
    `0 <= days_left <= days`, sorted by `days_left`, `at = days_left / days`.
  - `LOOK_KEY = 'vs-look'`; `getLook(storage = globalThis.localStorage) -> 'plain'|'charts'` (`'charts'` only when
    stored exactly; any throw → `'plain'`); `setLook(look, storage = globalThis.localStorage) -> void` (swallows throws).

`PLAIN_3B` copy (exact):

| Code | Meaning | If empty |
|---|---|---|
| 4(A)(1) | Credit on imported goods | Your CA adds it on the portal if the shop imported goods. |
| 4(A)(2) | Credit on imported services | Your CA adds it on the portal if the shop imported services. |
| 4(A)(3) | Credit where the shop paid the tax itself (reverse charge) | Your CA adds it on the portal if it applies. |
| 4(A)(4) | Credit passed on by a head office (ISD) | Your CA adds it on the portal if it applies. |
| 4(A)(5) | Credit you can claim on this month's bills | No bill is ready to claim yet. |
| 4(B)(1) | Credit to give back: blocked items and shared use | Your CA works this out on the portal. |
| 4(B)(2) | Credit to give back: other reasons, like a supplier who did not pay | Your CA works this out on the portal. |
| 4(C) | Credit left after giving back | Filled once the lines above are. |
| 4(D)(1) | Credit given back earlier, claimed again now | Your CA adds it on the portal if it applies. |
| 4(D)(2) | Credit you cannot claim (time limit, place of supply) | Your CA adds it on the portal if it applies. |

- [ ] **Step 1: Write the failing tests** in `frontend/src/pictures.test.mjs`:

```js
import assert from 'node:assert';
import { flowLines, widths, plainLine, stripPoints, getLook, setLook, LOOK_KEY } from './components/pictures/model.js';

const itc = [
  { kind: 'ready', line: 'Ready to claim', why: 'w', bills: 10, gst: '27787.50' },
  { kind: 'cancelled', line: 'Held back: registration cancelled', why: 'w', bills: 2, gst: '11232.00' },
  { kind: 'later', line: 'Comes in a later month', why: 'w', bills: 0, gst: '0' },
  { kind: 'duplicates', line: 'Duplicate entry', why: 'w', bills: 1, gst: null },
];
assert.deepEqual(flowLines(itc).map((l) => [l.kind, l.tone]), [['ready', 'success'], ['cancelled', 'danger']]);
assert.deepEqual(flowLines([]), []);

assert.deepEqual(widths(['30', '10']), [75, 25]);
assert.deepEqual(widths(['27787.50']), [100]);
assert.deepEqual(widths(['0', null]), [0, 0]);
assert.ok(widths(['0.10', '0.20']).every(Number.isFinite));

assert.equal(plainLine({ code: '4(A)(5)', label: 'All other ITC', total: '100.00', source: 's' }).meaning, "Credit you can claim on this month's bills");
assert.equal(plainLine({ code: '4(A)(5)', label: 'x', total: '100.00' }).filled, true);
assert.equal(plainLine({ code: '4(A)(1)', label: 'x', total: null }).filled, false);
assert.deepEqual(plainLine({ code: '5(1)', label: 'Exempt supplies', total: null, source: 'No data in Vouchsafe' }),
  { code: '5(1)', meaning: 'Exempt supplies', filled: false, ifEmpty: 'No data in Vouchsafe' });

const rows = [{ date: '2026-12-20', days_left: 31, label: 'b' }, { date: '2026-11-20', days_left: 1, label: 'a' },
  { date: '2026-11-01', days_left: -18, label: 'past' }, { date: '2027-01-20', days_left: 62, label: 'far' }];
assert.deepEqual(stripPoints(rows).map((p) => p.label), ['a', 'b']);
assert.equal(stripPoints(rows)[0].at, 1 / 45);
assert.deepEqual(stripPoints([{ date: 'x', days_left: 90, label: 'far' }]), []);

const store = (v) => ({ v, getItem() { return this.v; }, setItem(k, x) { this.v = x; } });
assert.equal(getLook(store(null)), 'plain');
assert.equal(getLook(store('charts')), 'charts');
assert.equal(getLook(store('weird')), 'plain');
assert.equal(getLook({ getItem() { throw new Error('private'); } }), 'plain');
const s = store(null); setLook('charts', s); assert.equal(s.v, 'charts');
assert.doesNotThrow(() => setLook('charts', { setItem() { throw new Error('private'); } }));
assert.equal(LOOK_KEY, 'vs-look');
console.log('pictures ok');
```

- [ ] **Step 2: Run to see it fail**

Run: `cd frontend && npm test`
Expected: FAIL, cannot find module `./components/pictures/model.js`.

- [ ] **Step 3: Write `model.js`** with the exports above. `widths`: percentages of the sum of `Number(v) || 0`;
  return all zeros when the sum is 0.

- [ ] **Step 4: Run the tests**

Run: `cd frontend && npm test`
Expected: `pictures ok`; `ℹ fail 0`.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/pictures/model.js frontend/src/pictures.test.mjs
git commit -m "Picture model: money lines, bar widths, plain GSTR-3B names, deadline points"
```

---

### Task 3: The Plain look on its pages

**Files:**
- Create: `frontend/src/components/pictures/MoneyFlow.jsx`, `PlainGstr3b.jsx`, `DeadlineStrip.jsx`
- Modify: `frontend/src/pages/client/ReturnPack.jsx` (after the `Headline`), `frontend/src/pages/client/Gstr3b.jsx`
  (top of the Table 4 section, table stays below), `frontend/src/pages/client/Deadlines.jsx` (after its `Headline`),
  `frontend/src/pages/work/Today.jsx` (inside the GSTR-3B dates card, above the first `Due`)

**Interfaces:**
- Consumes: Task 2's `model.js`; `money`, `monthOf` from `pages/shared.jsx`.
- Produces (default exports; Task 5 adds Charts bodies behind the same props):
  - `MoneyFlow({ itc, month })` — `itc` = `/api/reconcile` `itc`. Renders `null` when `flowLines(itc)` is empty.
    Heading `Where ${month}'s GST goes` (`month` from `monthOf(data.period)`). One row per line: label, a bar
    (`widths` of the lines' `gst`, colour by `tone`, same tone classes as `ui/Headline.jsx`'s `INK`), `money(gst)`,
    `${bills} bill(s)`, and `why` in small text. Ready line first, as the server sends it.
  - `PlainGstr3b({ table4 })` — one row per `plainLine(row)`: ✓ and the row's `total` through `money()` when
    `filled`, else "Not here" and `ifEmpty`; the code in small mono text after the meaning. Above the rows, when
    4(A)(5) is filled, a split bar of its `igst`/`cgst`/`sgst`/`cess` (non-null heads only) with each head's
    `money()` figure as text. Sentence: `GSTR-3B Table 4 in plain words: what you can claim and what your CA adds.`
  - `DeadlineStrip({ points, compact = false })` — `points` from `stripPoints`. A horizontal line for 45 days with
    "Today" at the left end and dots at `left: at*100%`; the labels are an ordered list under the line
    (`new Date(date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })`, label, "in N days" / "tomorrow"), never positioned text (no overlap on a phone). Empty → the text
    "No due dates in the next 45 days." `compact` hides the list and keeps dots plus a one-line summary of the
    first point.
- Page wiring: Deadlines → `stripPoints(data.rows.map((r) => ({ date: r.due, days_left: r.days_left, label: r.form })))`.
  Today → `stripPoints(data.deadlines.map((d) => ({ date: d.date, days_left: d.days_left, label: `GSTR-3B · ${d.clients.length} client${d.clients.length === 1 ? '' : 's'}` })))`,
  `compact`. Return pack → `<MoneyFlow itc={data.itc} month={monthOf(data.period)} />` when `data`.
  GSTR-3B → `<PlainGstr3b table4={data.table4} />` when `data`.

- [ ] **Step 1: Build the three components and wire the four pages** as above. No new tests here: the logic is
  in Task 2; these only lay it out.

- [ ] **Step 2: Build**

Run: `cd frontend && npm run build`
Expected: `✓ built`, no errors.

- [ ] **Step 3: Check in the browser** (`.claude/launch.json` server `dashboard-main`, port 8010; open "Open the
  CA's day"). On Return pack, GSTR-3B draft, Deadlines and Today, at 1440 px and 390 px: the pictures show, figures
  match the tables below them, `document.documentElement.scrollWidth` equals the viewport width, no console errors, and the print preview
  (Ctrl P) shows each picture with its figures.
  Switch client to one with fewer problems (Client menu) and confirm a single-line money picture still looks right.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/pictures/MoneyFlow.jsx frontend/src/components/pictures/PlainGstr3b.jsx \
  frontend/src/components/pictures/DeadlineStrip.jsx frontend/src/pages/client/ReturnPack.jsx \
  frontend/src/pages/client/Gstr3b.jsx frontend/src/pages/client/Deadlines.jsx frontend/src/pages/work/Today.jsx
git commit -m "Show where the GST goes, GSTR-3B in plain words and a deadline strip"
```

---

### Task 4: The look switch in Settings

**Files:**
- Modify: `frontend/src/pages/Settings.jsx`

**Interfaces:**
- Consumes: `getLook`, `setLook` from `components/pictures/model.js`; `Chips` from `pages/shared.jsx`.
- Produces: a card "Picture style" with `Chips` options `[['plain', 'Plain'], ['charts', 'Charts']]`, value from
  `getLook()`, on pick `setLook(k)` and local state update; one line under it: "Changes the pictures on Return pack,
  GSTR-3B draft, Deadlines and Today. Kept in this browser."

- [ ] **Step 1: Add the card** (same `card p-4` section style as the others on the page). Render it outside the
  `{data && ...}` block so it works even if settings fail to load.

- [ ] **Step 2: Build and check:** `cd frontend && npm run build`; in the browser pick Charts, reload Settings,
  it stays on Charts; `localStorage.getItem('vs-look') === 'charts'`.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/Settings.jsx
git commit -m "Choose the picture style in Settings"
```

---

### Task 5: The Charts look

**Files:**
- Modify: `frontend/package.json`, `frontend/package-lock.json` (via npm)
- Create: `frontend/src/components/pictures/MoneyFlowCharts.jsx`, `Gstr3bCharts.jsx`, `DeadlineStripCharts.jsx`
- Modify: `MoneyFlow.jsx`, `PlainGstr3b.jsx`, `DeadlineStrip.jsx` (pick the body by look)

**Interfaces:**
- Consumes: Task 2's model; Task 3's props (each Charts body takes the same props as its Plain component).
- Produces: in each of the three components,
  `const Charts = lazy(() => import('./XCharts').catch(() => ({ default: PlainBody })));` and
  `getLook() === 'charts' ? <Suspense fallback={<PlainBody {...props} />}><Charts {...props} /></Suspense> : <PlainBody {...props} />`,
  where `PlainBody` is the Task 3 rendering moved into a local function. Charts bodies:
  - `MoneyFlowCharts`: Recharts `Sankey` inside `ResponsiveContainer` (height 320, 240 on screens under 640 px):
    one source node `${month}'s GST` → one node per `flowLines` line, link `value` = `Number(gst)`, node colours by
    tone. Node labels via a custom `node` renderer showing the label and `money(gst)`.
  - `Gstr3bCharts`: the same `plainLine` rows as text (reuse the Plain list), with the head split drawn as a
    horizontal Recharts `BarChart` (`layout="vertical"`), one bar per non-null head, `LabelList` with `money()`.
  - `DeadlineStripCharts`: Recharts `ScatterChart`, X axis `0–45` days with ticks "Today", "+15", "+30", "+45",
    one point per `stripPoints` point, `LabelList` showing the label; the ordered text list under it as in Plain
    (hidden when `compact`).
  - Each Charts body: `<figure aria-label={sentence}>`, a `<figcaption>` with the same sentence, and a
    `<ul className="sr-only">` of label + figure for every point.

- [ ] **Step 1: Install**

Run: `cd frontend && npm install recharts@^3`
Expected: added to `dependencies`; `npm run build` still passes.

- [ ] **Step 2: Write the three Charts bodies and the look switch** in the three components.

- [ ] **Step 3: Build and check the split**

Run: `cd frontend && npm run build`
Expected: `✓ built`; the `index-*.js` chunk stays within 10 kB of before (about 430 kB) and a separate chunk
holds Recharts. `grep -l "Sankey" dist/assets/index-*.js` prints nothing.

- [ ] **Step 4: Run all frontend tests**

Run: `cd frontend && npm test`
Expected: `ℹ fail 0`.

- [ ] **Step 5: Check in the browser** with Charts chosen in Settings: the four pages at 1440 px and 390 px, no
  sideways scroll, no console errors, figures equal the Plain look's. With reduced motion emulated
  (`matchMedia` forced, or the OS setting), the charts do not animate.

- [ ] **Step 6: Check the fallback:** with Charts chosen, stop the server, reload from the built files' cache or
  block the Recharts chunk in DevTools, open Return pack: the Plain picture shows and the page works.

- [ ] **Step 7: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/components/pictures/
git commit -m "Charts look for the three pictures, loaded only when chosen"
```

---

### Task 6: Docs and the whole check

**Files:**
- Modify: `CHANGELOG.md` (`[Unreleased]` → `### Added`), `PLAN.md` (Progress log, newest first),
  `AGENTS.md` (frontend layout line: add `components/pictures/`)

- [ ] **Step 1: Write the entries.** CHANGELOG: one bullet for the three pictures and the Settings switch, one for
  the server's per-line `gst`. PLAN.md progress log: what changed, that both looks exist for comparison, what is
  unverified, next step "Dakshan picks a look; delete the other (its `*Charts.jsx` files or the Plain bodies, the
  Settings card and, if Plain wins, the `recharts` dependency)".

- [ ] **Step 2: Run everything**

Run: `uv run pytest -q && cd frontend && npm test && npm run build`
Expected: all pass (670 Python tests), `✓ built`.

- [ ] **Step 3: Click through every menu page** in both looks at 1440 px: no console errors.

- [ ] **Step 4: Commit**

```bash
git add CHANGELOG.md PLAN.md AGENTS.md
git commit -m "Log the GST pictures and the two looks"
```

Do not push or open a pull request: Dakshan compares the looks first.
