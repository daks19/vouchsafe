# UI and workflow upgrades (Phase H) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task
> (or superpowers:subagent-driven-development). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Vouchsafe a work queue a CA trusts: one name per money figure, a queue that says why and what next,
a case that opens first on a phone, task-led first use, a useful Ask, and motion that only explains state changes.

**Architecture:** Backend changes stay in deterministic Python (`Decimal`, rule cards, number guard); the React app
reads them. New shared pieces: `src/gstagent/credit.py` (one money breakdown every page uses), `frontend/src/route.js`
hash parameters (filters live in the address, so Back restores them), `frontend/src/search.js` (Ctrl K ranking).
Everything else extends existing components.

**Tech Stack:** Python 3.12 + FastAPI + pytest (uv); React 19, Tailwind v4, Vite, lucide-react. No new dependencies.

**Spec:** the brief at `/home/dakshan/Projects/GAVS/vouchsafe-video-upgrades-claude-prompt.txt` and the live review at
`/home/dakshan/Projects/GAVS/gpt/Vouchsafe-live-UI-review-2026-12-09.md` (both outside the repo; the review names
other teams' products: **never copy those names into the repo, commits or PRs**).

**Phases left: 6** (H2 to H7; H1 is done). Each is one branch and one PR. Do them in order.

## Before H2 (Dakshan)

Merge #72 to #79, then the H1 PR, in order (`gh pr merge N --repo daks19/vouchsafe --merge --admin`). H2 and H6 remove
parts of #77 and #78 (hero glow, floating phone, scroll reveal, count-up); that is intended.

## Global Constraints

- No AI attribution in commits or PRs: no `Co-Authored-By`, no "Generated with" line. Never name other teams' products.
- All data fictional. Never add a real person's GSTIN, PAN, phone or bill.
- Money is `Decimal` in Python and travels as a string in JSON. **The frontend never adds, subtracts or rounds money**:
  every rupee figure it shows comes formatted from the API (`rupees()` in `rules/logic.py`).
- The LLM never computes. Every figure in a text passes `guard.check()`. Ask stays read-only.
- Prepare, never file. No money movement, no automatic filing, no automatic IMS Reject. Every outward action keeps
  its human approval and its approval hash. Label every simulation.
- Every language, never one regional default. Do not add new owner-facing sentences: `owner_lines.json` holds recorded
  translations of fixed templates; a new template shows in English offline. Reuse templates, change only figures.
- Plain, short wording for CAs and shop owners. Banned in new copy: "quiet", "real" as filler, "seamless", "effortless",
  two-word slogan sentences, eyebrow badges above headings, sparkle icons, decorative numbering (real workflow step
  numbers stay).
- One branch per phase: `dakshan/<name>` from an up-to-date `main`. If the previous phase's PR is not merged yet,
  branch from it and write "Stacked on #N: merge that first." at the top of the PR body. Never force-push.
- Commit only files you changed, staged by name (never `git add -A`: `frontend/node_modules` is a symlink in worktrees).
- Every PR: a PLAN.md Progress log entry (newest first: what changed, where it was left, what is unverified, next), a
  CHANGELOG.md `[Unreleased]` entry, and the test count in AGENTS.md. Do not merge: only Dakshan merges.
- Checks before every PR: `uv run pytest -q`, `cd frontend && npm test && npm run build` (`npm test` exists from H2.1),
  then click through the offline dashboard at 1366 px and 390 px wide.
- Motion values (H6 defines them as tokens): entrance ease-out `cubic-bezier(0.16, 1, 0.3, 1)`, movement ease-in-out
  `cubic-bezier(0.65, 0, 0.35, 1)`, 150 to 250 ms, exit 20% shorter (160 ms for 200 ms), stagger 30 ms, press scale
  0.97, popover entrance from scale 0.95. No infinite loops, no bounce. All motion off under `prefers-reduced-motion`.
- Status colour is never alone: every status shows text and an icon too.

## How to run things

```bash
cd /home/dakshan/Projects/GAVS/gst-agent
uv sync && (cd frontend && npm install)
uv run pytest -q
(cd frontend && npm run build) && uv run python -m gstagent.dashboard --port 8016          # demo, offline
uv run python -m gstagent.dashboard --real --var /tmp/vs-real --port 8017                    # real mode
```

Real mode: create a fictional CA account on the page (any `@example.com` address, a password you generate and keep in
`/tmp/vs-real/README`), then press *Sample client*. Browser checks: the built-in browser at `http://127.0.0.1:8016`,
`resize_window` 1366x900 and 390x844. Reduced motion: the Playwright browser's `browser_emulate_media` with
`reducedMotion: 'reduce'`.

Sample figures used in tests (demo start state, nothing approved yet):

| Name on screen | Meaning | Bills | GST |
|---|---|---|---|
| Ready to claim | match GSTR-2B, no open case holds them | 31 | ₹1,61,970.50 |
| Claimable as filed | TSW/1489: the GST GSTR-2B shows on a bill with a different amount; the CA decides | 1 | ₹8,100 |
| Held back | book bills a case holds: not reported 3 (₹9,810), amount differs 1 (₹1,620 of ₹9,720), registration cancelled 3 (₹16,047) | 7 | ₹27,477 |
| On the portal, no bill | CP/7781, invoice value ₹73,160 | 1 | ₹11,160 |
| Duplicate entry | SGT/1088, the copy is never claimed | 1 | ₹3,285 |
| GST at stake on open cases | Held back + On the portal, no bill, on open cases (= the sum of the six case stakes) | 6 cases | ₹38,637 |

Check: book GST ₹2,00,832.50 = ₹1,61,970.50 + ₹9,810 + ₹9,720 + ₹16,047 + ₹3,285 (`tests/test_credit.py`).

## Review Focus

1. **A phone opens a case link.** At 390x844, from Today → Open case, the case heading, supplier and invoice line and
   current Journey step are on screen before any scroll; Back returns to Today with the same filter. Test: H3.1.
2. **A hand-typed or stale address.** `#cases?show=bogus` falls back to All; `#supplier/100%` and `#case/0/%E0%A4`
   do not throw (today `decodeURIComponent` throws). Test: H2.1 `route.test.mjs`.
3. **Ask while the client changes.** A real-mode CA asks, switches client before the answer arrives: the late answer
   is dropped and the log is empty for the new client. Test: H5.2 browser check with a slowed fetch.
4. **Long scripts on a small phone.** Owner view in Malayalam, Tamil and Bengali at 390 px: Send and Don't send stay
   on screen, nothing overflows, the override is kept on reload. Test: H3.5 browser check.
5. **Totals that silently drift.** Every money total on Return pack, Owner, Impact, Cases and Ask comes from
   `credit.breakdown()` (H1, done). Any new page that shows money reads `/api/money` or the same breakdown; never
   add rupees in the frontend.

---

## Phase H1: One set of money words (done: branch `dakshan/money-words`)

Built, so later phases use it rather than redo it:

- `src/gstagent/credit.py`: `breakdown(matches, bills, portal, cases, period_start, open_ids) -> dict` with `ready`,
  `as_filed`, `held` (`by_kind`: `not_reported`, `amount_differs`, `cancelled`), `portal_only`, `duplicates`, `later`,
  `stake_by_case`, `at_stake`, `at_stake_parts` (`held` / `portal_only`, each `{gst, bills}`, open cases only);
  `jsonable()` turns Decimals into text. In `dashboard.py`, `money()` builds it for the cases as they stand (call
  under the lock); `GET /api/money` returns it.
- Rule card `itc.amount_mismatch@1` (`claim_as_filed`, `held`; `verify_before_release`).
- **D1 as built:** TSW/1489's ₹8,100 is shown as *Claimable as filed, the CA decides*. It is **not** added to Ready to
  claim, because the read-back's offline translations are recorded for its exact English text in 10 languages: a new
  total would show the read-back in English in the demo. Do not change read-back or owner sentences.
- Owner view: the held card counts 7 book bills; the portal invoice with no bill is its own card (`no_bill`).
- Return pack: "For GSTR-3B" (Ready to claim with tax heads), then "Not in that figure, and why" with Book GST,
  GSTR-2B GST and Held back per line, each line listing its bills. `/api/reconcile` `itc` lines carry `kind`.
- Reconciliation: a Held back column (the matcher's `at_risk`). Data pages show paise with two digits (₹41,439.50).
- Cases (`/api/cases` `at_stake_parts`, per-case stakes from `stake_by_case`), Impact ("Ready to claim", "GST at stake
  on open cases") and Ask (`assistant.context(..., at_stake_parts)`) name the same totals.
- Tests: `tests/test_credit.py`, plus updates in `test_owner.py`, `test_data_pages.py`, `test_assistant.py`. 497 tests.

## Phase H2: Work queue and navigation (branch `dakshan/work-queue`)

Done when: Today and Portfolio lead with what can be opened and why, filters live in the address (Back restores them),
narrow screens show daily pages plus a *More* menu, and Ctrl K finds pages, aliases and cases by keyboard.

### Task H2.1: Filters in the address

**Files:**
- Modify: `frontend/src/route.js`, `frontend/src/route.test.mjs`, `frontend/src/components/Tabs.jsx` (move `tabFor`
  into `route.js`), `frontend/src/pages/Today.jsx` (`caseFromHash` must not throw), `frontend/package.json`

**Interfaces:**
- Produces (`route.js`, no imports so node can test it):
  - `splitHash(hash: string) -> { path: string, params: URLSearchParams }` (`'#today?show=shop'` → `today`, `show=shop`)
  - `setHashParam(key: string, value: string, fallback: string) -> void`: rewrites the current address with
    `history.replaceState` (no `hashchange`, no new history entry); drops the key when `value === fallback`.
  - `safeDecode(s: string) -> string | null` (null when `decodeURIComponent` throws)
  - `routeFor` and `tabFor` use `splitHash(...).path`.
- `package.json`: `"test": "node --test"` (runs every `src/**/*.test.mjs`).

- [ ] **Step 1:** Add to `route.test.mjs`:

```js
assert.equal(routeFor('#today?show=shop', false), 'today');
assert.equal(routeFor('#cases?show=bogus', false), 'cases');
assert.equal(tabFor('#cases?show=you'), 'cases');
assert.equal(tabFor('#case/0/'), 'cases');
assert.equal(splitHash('#portfolio?priority=overdue').params.get('priority'), 'overdue');
assert.equal(safeDecode('100%'), null);
assert.equal(safeDecode('Bharath%20Electricals'), 'Bharath Electricals');
```

- [ ] **Step 2:** `cd frontend && npm test` → FAIL. **Step 3:** Implement; `caseFromHash` and the supplier route use
  `safeDecode` (a bad address shows the page's "not found" text, never a crash).
- [ ] **Step 4:** `npm test` → PASS. **Step 5:** Commit: `git commit -m "Filters in the page address; bad addresses no longer crash"`.

### Task H2.2: Today as a work queue

**Files:**
- Modify: `src/gstagent/today.py` (sort, `openable` count), `frontend/src/pages/Today.jsx`,
  `frontend/src/components/ui/StatTile.jsx`
- Test: `tests/test_today.py`

**Interfaces:**
- Produces: `/api/today` adds `"openable": int` (needs-you cases with a link) and `"scope": {"clients": int,
  "counted_only": int}`; `needs_you` sorted by `(days_left, -amount, client)` (amount as `Decimal`, missing = 0).
- `StatTile`: a value of `0` always renders with the neutral tone; `useCountUp` is removed (figures stay still).

- [ ] **Step 1:** Tests: `openable == 6` in the demo; within the same `days_left`, the larger amount comes first.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement backend.
- [ ] **Step 4:** Frontend:
  - Filter state from `?show=` (`you|week|shop|supplier`, default `you`), written back with `setHashParam`.
  - Above the tiles, the focal line: **"6 decisions you can open"**, then in small text "14 need you across 15
    clients; 8 fictional sample clients are counted, not opened." (figures from `openable`, `tiles`, `scope`).
  - Tiles stay the filters, in one compact row; the zero tile is neutral.
  - Each queue row: who waits, as icon + text (`UserRound` Needs you, `Store` Waiting on shop, `Truck` Waiting on
    supplier); client · supplier invoice; money with its label; the reason; days to the GSTR-3B date; one button
    "Open case".
  - Counted-only clients move into a closed `<details>` under the queue: "Counted, not open here (8)".
  - Latest replies: show 3, then a `<details>` "All replies (n)".
  - Deadlines: each date names its clients and the action "Prepare the return pack" linking `#return-pack`.
- [ ] **Step 5:** Browser: `#today?show=shop` → Open case → Back shows the shop filter still pressed. Commit:
  `git commit -m "Today: what you can open first, why each case is here"`.

### Task H2.3: Portfolio rows say why and link

**Files:** `src/gstagent/portfolio.py` (`row()`), `src/gstagent/workspaces.py` (link per client),
`src/gstagent/dashboard.py` (demo link), `frontend/src/pages/data.jsx` (`Portfolio`), `tests/test_portfolio.py`

**Interfaces:**
- Produces: each row gains `why: str` (fixed templates: overdue → "GSTR-3B was due {dd-mm-yyyy}"; this_week →
  "GSTR-3B due in {n} days"; needs_you → "{n} cases need you"; waiting → "{n} cases wait on others"; clear → "No open
  cases"; unopened → "Not opened since the server restarted") and `link: str | None` (real mode `#case/<id>/`; demo:
  `#cases` for the sample shop, `None` for the fictional counted-only clients).

- [ ] **Step 1:** Tests: every priority yields its `why`; demo rows other than the sample shop have `link is None`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** Frontend: name links when `link`, else "name · sample,
  counted only"; a `Why` column beside Priority; the chart's bar filter goes to `?priority=` and is read on load.
- [ ] **Step 5:** Commit: `git commit -m "Portfolio: a reason beside each priority; open clients link"`.

### Task H2.4: Navigation on narrow screens

**Files:** `frontend/src/components/Shell.jsx`

- Under 1100 px the row shows Search, Ask, the four Work pages, the current page if it is elsewhere, and a **More**
  button. More opens a panel (`popover="auto"`, `popoverTarget` on the button) listing the Client, Tools, Records and
  Admin groups with their headings, icon and text. Escape and a click outside close it (native popover); focus goes
  back to More (listen for the `toggle` event; when `newState === 'closed'` and focus is inside or on `body`, focus the
  button). Position the panel under the button from its `getBoundingClientRect()` on open. 1100 px and up: unchanged.
- [ ] **Step 1:** Implement. **Step 2:** Browser at 390: More opens, Tab moves through links, Escape returns focus to
  More, choosing a page closes the panel. **Step 3:** Commit: `git commit -m "Narrow screens: daily pages in the row, the rest under More"`.

### Task H2.5: Ctrl K finds pages, words like 2B and ITC, and cases

**Files:**
- Create: `frontend/src/aliases.js`, `frontend/src/search.js`, `frontend/src/search.test.mjs`
- Modify: `frontend/src/components/Shell.jsx`

**Interfaces:**
- `aliases.js`: `export const ALIASES = { reconcile: ['2B', 'GSTR-2B', 'match', 'books'], missing: ['2B', 'not in 2B',
  'missing bills'], 'return-pack': ['ITC', '3B', 'GSTR-3B', 'claim', 'read-back', 'credit'], deadlines: ['3B', 'due',
  'calendar', 'late fee'], ims: ['IMS', 'accept', 'reject', 'pending'], notices: ['37A', 'DRC', 'notice', 'interest'],
  eway: ['EWB', 'e-way', 'vehicle'], suppliers: ['vendor', 'supplier', 'chase'], audit: ['log', 'history',
  'fingerprint', 'evidence'], conversations: ['messages', 'replies', 'chat'], owner: ['owner', 'phone', 'language'],
  bills: ['photo', 'upload', 'bill'], portfolio: ['clients'], impact: ['results', 'time saved'], settings:
  ['language', 'people', 'AI key'] }`
- `search.js`: `rank(entries, query, { group }) -> entries`. `entry = { id, label, href, group, kind: 'page'|'case'|'shortcut', words: string[], suggest?: boolean }`.
  Score (case-insensitive): label or a word equals the query 100; starts with it 80; a word in the label starts with
  it 60; contains it 40; no match → dropped. +10 when `entry.group === group`. Cases rank only by label and words
  (supplier, invoice no). Ties keep input order. Empty query → the `suggest` entries in input order.
- Shell: entries = the allowed pages (with `ALIASES`), shortcuts (`Cases waiting on you` → `#cases?show=you`, `Waiting
  on the shop` → `#today?show=shop`), and the open cases of the client on screen (fetched with `getCases()` when the
  palette opens; errors ignored). Suggested before typing: up to 3 cases waiting on you, the two shortcuts, then the
  pages of the current group. The input is a `role="combobox"` with `aria-controls` and `aria-activedescendant`; the
  list is `role="listbox"`; Arrow keys move, Enter opens the active entry, Escape closes; on close, focus returns to
  the element focused before opening. The trigger shows "Search" and `Ctrl K` (`⌘K` on Mac) at 640 px and up.

- [ ] **Step 1:** `search.test.mjs`:

```js
const E = [['today','Today','Work'],['reconcile','Reconciliation','Client'],['missing','Still missing','Client'],
  ['return-pack','Return pack','Client'],['deadlines','Deadlines','Client']].map(([id,label,group]) =>
  ({ id, label, href: `#${id}`, group, kind: 'page', words: ALIASES[id] ?? [], suggest: id === 'today' }));
const cp = { id: 'c1', label: 'Chamundi Packaging CP/7781', href: '#case/0/x', group: 'Cases', kind: 'case', words: ['CP/7781'] };
assert.deepEqual(rank(E, '2b', {}).slice(0, 2).map((e) => e.id).sort(), ['missing', 'reconcile']);
assert.equal(rank(E, 'itc', {})[0].id, 'return-pack');
assert.ok(rank(E, '3B', {}).slice(0, 2).some((e) => e.id === 'deadlines'));
assert.deepEqual(rank(E, '', {}).map((e) => e.id), ['today']);
assert.equal(rank([...E, cp], 'cp/77', {})[0].id, 'c1');
assert.equal(rank(E, 'zzz', {}).length, 0);
```

- [ ] **Step 2:** `npm test` → FAIL. **Step 3:** Implement `search.js`, `aliases.js`, then Shell.
- [ ] **Step 4:** `npm test` → PASS; browser: Ctrl K, type `2b`, ArrowDown, Enter opens Still missing; Escape returns
  focus to the button that opened it; real mode shows only real-mode pages.
- [ ] **Step 5:** Commit, PLAN/CHANGELOG/AGENTS, push, PR "Work queue first: Today, Portfolio, navigation and search".

---

## Phase H3: The case first, on every screen (branch `dakshan/case-first`)

Done when: at 390x844 a case link shows the case before any scroll and Back restores the queue filter; the case says
whose turn it is and why it waits; a closed case ends with what happened and the next case; Owner view leads with
the next draft and its recipient in the saved language.

### Task H3.1: Phone opens the case, Back returns to the queue

**Files:** `frontend/src/App.jsx` (`Workspace`), `frontend/src/components/CaseQueue.jsx`

- Queue filter `group` reads `?show=` on load and on every hash change (`all|open|you|others|done`, default `all`)
  and writes it with `setHashParam`. A hash that is the cases page without a case clears the selection.
- Under 900 px: with a case selected and the demo guide closed, the queue column gets `max-[899px]:hidden` and the
  detail column shows first, starting with a link "← Back to cases" to `#cases` plus `?show=` when not `all`. With no
  case selected, the detail placeholder is hidden under 900 px. On selecting a case under 900 px, `window.scrollTo(0, 0)`.
  While the demo guide is open, keep today's layout (its steps press buttons in both columns).
- The PageHeader subtitle is hidden under 900 px when a case is selected.
- [ ] **Step 1:** Implement. **Step 2:** Browser at 390x844, from `#today` → Open case: run
  `[...document.querySelectorAll('[aria-label="Case detail"] h2, [aria-label="Where this case is"] [aria-current="step"]')].every((e) => e.getBoundingClientRect().bottom < 844)`
  → `true`. Back → Today with its filter. At 1366 both columns show as before.
- [ ] **Step 3:** Commit: `git commit -m "Phones open the case first; Back returns to the filtered queue"`.

### Task H3.2: Tools out of the decision's way

**Files:** `frontend/src/App.jsx`

- Under the queue keep `BillUpload` and `ReadBack` visible. Put `NotChased`, `ImsList` and `CostsAndJobs` in a
  `<details>` "More for this client: bills not chased, IMS list, costs". When the demo guide opens, set the
  details element's `open = true` (ref), so every guide step still finds its button.
- [ ] **Step 1:** Implement. **Step 2:** Run the demo guide through all 14 steps at 1366: each step finds its button.
- [ ] **Step 3:** Commit: `git commit -m "Cases: less around the decision"`.

### Task H3.3: Whose turn, and why it waits

**Files:** `frontend/src/components/caseWords.js` (`nextStep`), `frontend/src/components/CaseDetail.jsx`,
`frontend/src/components/Journey.jsx`, `frontend/src/status.js`

**Interfaces:**
- `nextStep(d)` also returns `turn: 'you' | 'shop' | 'supplier' | 'portal' | 'ca' | 'done'` and
  `blocked: string | null` (from `d.status === 'needs_retry'` or `d.last_error`: the server's own words).
- `STATUS[...]` gains `icon` (lucide): waiting_approval `UserRound`, waiting_reply `Store`, waiting_supplier `Truck`,
  waiting_ca `Scale`, needs_retry `AlertTriangle`, resolved `CheckCircle2`, declined `MinusCircle`. `Badge` shows
  the icon instead of the dot wherever `STATUS` is used.

- CaseDetail head: drop the eyebrow line above the heading; the heading is the issue, then supplier · invoice · date,
  then a meta line "{workflow label} · {W1|W2|W3}". Next-step card starts with the turn icon and `step.who`; a
  `blocked` reason shows as a red line with `AlertTriangle` and the Try again button.
- The approval button bar is `sticky bottom-0` at every width (add `pb-[env(safe-area-inset-bottom)]`).
- Journey: the current step shows the turn icon. Keep the step numbers (they are the real workflow steps).
- [ ] **Step 1:** Implement. **Step 2:** Browser: each of the six demo cases shows a turn line with icon and text;
  force `needs_retry` with the demo's failing path if one exists, else check the code path by reading it.
- [ ] **Step 3:** Commit: `git commit -m "Case: whose turn it is, and why it waits"`.

### Task H3.4: A closed case ends with what happened and what is next

**Files:** `frontend/src/components/CaseDetail.jsx`, `frontend/src/App.jsx`

**Interfaces:** CaseDetail gains `nextHref: string | null` (Workspace: the first case in the queue's "Waiting on you"
order other than this one, via `caseHref`).

- When `d.status` is `resolved` or `declined`, the next-step card becomes "Case closed" (`CheckCircle2`) or
  "Declined" (`MinusCircle`) with `d.outcome` (the server's text), then: "See it in the audit trail" (`#audit?case=` +
  encoded id), for W3 "Print the evidence pack", and "Next case that needs you" (`nextHref`) or "Nothing else needs
  you. Back to Today". The card plays `animate-pop` once; the text stays.
- [ ] **Step 1:** Implement. **Step 2:** Browser: approve CP/7781, reply "Never ordered", send to the CA, press "Keep
  Pending in IMS": the closed card shows the outcome and the next case link works.
- [ ] **Step 3:** Commit: `git commit -m "A closed case says what happened and opens the next one"`.

### Task H3.5: Owner view leads with the next draft, in the saved language

**Files:** `src/gstagent/dashboard.py` (`/api/owner`, `/api/settings`), `frontend/src/pages/OwnerView.jsx`,
`tests/test_owner.py`, `tests/test_data_pages.py`

**Interfaces:**
- `/api/owner` adds `"saved_lang": <the app's lang>` (the language the owner's messages use; in real mode the
  client's language). `/api/settings` `business.language` = that same language (today it shows the sample profile's
  Kannada while the demo runs in another language).

- [ ] **Step 1:** Tests: `GET /api/owner?lang=hi-IN` on a `make_app(lang="ta-IN")` app → `lang == "hi-IN"`,
  `saved_lang == "ta-IN"`; `/api/settings` `business.language == "Tamil"` for that app.
- [ ] **Step 2:** FAIL. **Step 3:** Implement backend.
- [ ] **Step 4:** Frontend:
  - One language control: "Language: தமிழ்" with a native `<select>` (min-h-12) listing the 11 languages by their own
    names. An override is kept in `sessionStorage` (`vs-owner-lang`); when it differs from `saved_lang`, a button
    "Back to தமிழ்" (the saved language's own name) clears it.
  - Card order: approval cards first, then the read-back, then due date, held, no bill, money, waiting.
  - Each approval card shows its recipient above the draft: `Send` icon, `nameOf(message.to)` and the message's
    language by its own name (no new sentence, so no new translation is needed). The owner's explanation lines stay
    above, in the owner's language; the draft stays in the recipient's language.
- [ ] **Step 5:** Browser at 390x844 in Tamil, Hindi, Bengali and Malayalam: the first approval card's recipient and
  draft start above 844 px, Send and Don't send fit, reload keeps the override. Commit, then
  PLAN/CHANGELOG/AGENTS, push, PR "The case first on a phone; owner view leads with the next draft".

---

## Phase H4: First use, sign-in and end states (branch `dakshan/first-use`)

Done when: the landing page has one heading and one main action that opens CP/7781; sign-in, a bill photo and the
sample case each end with what happened and where to go next; empty, filtered-empty, loading and error states have
their own words and a next action.

### Task H4.1: Landing page

**Files:** `frontend/src/components/Landing.jsx`, `frontend/src/App.jsx` (the `onOpen` prop), `tests/test_dashboard.py`

- Constant `FIRST_CASE = 'W1:29CHCFC7955B1Z0|CP/7781'` (comment: the sample shop's W1 case, `data/synthetic`). Main
  button "Follow invoice CP/7781" → `#case/0/${encodeURIComponent(FIRST_CASE)}`; second, plain link "Explore the CA
  workspace" → `#today`. The header and the closing band use the same main action.
- One `h1`. Remove: `.hero-glow`, `animate-float`, every `data-reveal` and `reveal-group` and their
  IntersectionObserver, the "Three people, one case" icon-card row (fold who acts into "How a case moves": each step
  names who does it: Vouchsafe, the shop or supplier, the owner, the CA).
- Phone: every message shows at once (no timers); a caption "Recorded translation (30 Nov 2026), fictional bill".
  Keep the language buttons.
- Keep the accuracy figures (from `/api/proof`) with their dataset named next to them.
- [ ] **Step 1:** Test (Python): the demo app's `/api/cases` contains a case with id `FIRST_CASE` (guards the link).
- [ ] **Step 2:** FAIL only if the id differs; then fix the constant. **Step 3:** Implement the page.
- [ ] **Step 4:** Browser 1366 and 390: one `h1` (`document.querySelectorAll('h1').length === 1`), the button opens
  the case. **Step 5:** Commit: `git commit -m "Landing: one heading, one action that opens a real sample case"`.

### Task H4.2: Sign-in and its end state

**Files:** `frontend/src/components/SignIn.jsx`, `frontend/src/App.jsx`, `frontend/src/pages/Today.jsx`

- One `h1` ("Sign in to Vouchsafe" / "Create your account"); Sign in is the only filled button; "Create an account"
  is a link-style button. Inputs keep `autoComplete` (`email`, `current-password`, `new-password`).
- After sign-in: go to `#today`; Today shows once (sessionStorage flag) a `role="status"` line "Signed in as {name}.
  {openable} decisions you can open." with a close button.
- [ ] **Step 1:** Implement. **Step 2:** Real mode browser check. **Step 3:** Commit.

### Task H4.3: Bill photo end state, and the sample case's choice

**Files:** `frontend/src/components/BillUpload.jsx`, `frontend/src/components/DemoControls.jsx`

- After an upload, a summary card (`role="status"`): what happened (the existing outcome sentence), fields read and
  how many unclear, the GSTIN check, then links: "Review the bill" (`#bill/<id>` when the response has one), "Open the
  case" (when `case_id` or `matched_case`), "Add another photo".
- DemoControls on a W1 case: under the quick replies, one fixed line each: Arrived → "asks the shop for the bill
  photo"; Never ordered → "goes to the CA to decide; nothing is rejected by itself"; Still coming → "checks again
  later". The reply that arrives shows the original words beside how it was read (already in history: make sure the
  PhoneChat bubble shows both).
- [ ] **Step 1:** Implement. **Step 2:** Browser: upload each of the three samples; each ends with its summary and
  working links. **Step 3:** Commit.

### Task H4.4: Empty, filtered-empty, loading and error states

**Files:** `frontend/src/components/table/DataTable.jsx`, `frontend/src/pages/data.jsx`

**Interfaces:** DataTable gains `emptyAction?: { label, href }`; when a search hides every row it shows "No rows match
“{q}”." with a "Clear search" button; `Page` errors show `role="alert"` with a "Try again" button that reloads that
page's data.
- Copy (one sentence + action): Bill inbox "No bill photos yet." → "Add a photo or try a sample below"; Still missing
  "Every bill in the books is in GSTR-2B." → "See Reconciliation"; Vendor chase "No supplier has a problem bill this
  month." → "See Reconciliation"; Conversations "No messages yet. Approve a question on a case; it and every reply
  show here." → "Open the cases"; IMS "No invoices in IMS for this period."; Audit "Nothing recorded yet."
- [ ] **Step 1:** Implement. **Step 2:** Browser: search `zzz` on three pages; stop the server once to see the error
  state and Try again. **Step 3:** Commit.

### Task H4.5: Client setup shows its steps and prefills what is safe (real mode)

**Files:** `frontend/src/components/ClientSetup.jsx`

- AddClient: the month defaults to last month (`MM-YYYY`, editable, visible); after a valid GSTIN, show "State:
  {code}" read from its first two digits (shown, not a separate input).
- ClientFiles: "Step {n} of 3" with a check per file already uploaded (GSTR-2B, purchase register, bill photos are
  optional and say so), counted from the client's own state the page already has.
- [ ] **Step 1:** Implement. **Step 2:** Real mode: add a fictional client end to end. **Step 3:** Commit, then
  PLAN/CHANGELOG/AGENTS, push, PR "First use: one sample case, clear end states".

---

## Phase H5: Ask Vouchsafe during real work (branch `dakshan/ask-work`)

Done when: Ask opens with questions for the page and client on screen, keeps a failed question with Retry, never
shows the last client's answers, and each answer names its source records and shows rows as a small table.

### Task H5.1: Answers carry sources and rows

**Files:** `src/gstagent/assistant.py`, `tests/test_assistant.py`

**Interfaces:** `answer()` also returns `sources: [{"label": str, "href": str, "kind": "case"|"page"|"rule"}]`,
`rows: {"columns": [str], "rows": [[str]], "hrefs": [str|None]} | None` and `scope: {"period": "MM-YYYY"}`.
- `_needs_me`: rows Supplier and invoice · Why · GST at stake, hrefs to cases; sources the cases.
- `_missing`: rows Supplier · Invoice · GST, hrefs `#missing?row=<invoice_no>`; source page Still missing.
- `_due`: source rule `gst.filing_calendar` (label "Rule: GST filing calendar", href `#deadlines`).
- `_open_total`: rows from `ctx["parts"]` (Held back, On the portal with no bill; H1 put them there); source page
  Return pack.
- `_claim`: source Return pack. `_act`, `_other`: `sources: []` (the UI says no source record backs it).
- Every row value is a figure already allowed by `_figures` (the guard checks `text`; rows are ctx values only).

- [ ] **Step 1:** Tests: the missing answer's row invoice numbers equal `[m["invoice_no"] for m in ctx["missing"][:6]]`
  and each GST cell equals `rupees(m["tax"])`; the due answer has `sources[0]["kind"] == "rule"`; `_other` has
  `sources == []`; the needs-me answer has one href per row, each starting `#case/`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5:** Commit.

### Task H5.2: The Ask panel

**Files:** `frontend/src/components/Ask.jsx`, `frontend/src/components/Shell.jsx`, `frontend/src/App.jsx`,
create `frontend/src/askSuggest.js` and `frontend/src/askSuggest.test.mjs`

**Interfaces:**
- `suggestFor(path: string, caseTitle: string | null) -> string[]` (4 questions): `reconcile`/`missing` lead with
  "Which bills are missing in GSTR-2B?"; `return-pack` with "How much can we claim this month?"; `deadlines` with
  "When is the next return due?"; a case page with `What is happening with ${caseTitle}?`; otherwise the server's
  `SUGGEST` order.
- Shell passes a `scope` key (client id, or `demo`) and the open case title; `<Ask key={scope} ...>` so a client
  change empties the log. Each request has an id; a reply for an older id is dropped.

- Header: "Ask about {client name}, {period}" and the existing "can't file, pay or send" line.
- The question stays in the input until an answer arrives; on error the message shows with **Retry** (same text).
- Answer: text; `rows` as a compact table (caption, money right-aligned, `tabular-nums`, each row a link when it has
  an href) with the text above as its plain equivalent; "Sources:" with links, or "No source record backs this
  answer." when empty; "Answered in {language}"; the existing provenance line.
- After a `needs_me` answer, a dismissible link "Show these on Cases" → `#cases?show=you`.
- Pending: one line with a spinner (`motion-reduce:animate-none`). Only the newest answer is announced (a separate
  `LiveRegion` with its first line; drop `aria-live` from the log). The new answer scrolls into view with
  `scrollIntoView({ block: 'nearest' })`; focus stays in the input.
- [ ] **Step 1:** `askSuggest.test.mjs`: `suggestFor('missing', null)[0] === 'Which bills are missing in GSTR-2B?'`;
  `suggestFor('cases', 'Tumkur Steel Works TSW/1489')[0]` contains `TSW/1489`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** `npm test` PASS; browser: empty → tap a suggestion →
  answer with table and sources → a row link opens the right page; stop the server, ask, see Retry keep the text.
- [ ] **Step 5:** Commit.

### Task H5.3: A linked row is highlighted on arrival

**Files:** `frontend/src/components/table/DataTable.jsx`, `frontend/src/pages/data.jsx`

**Interfaces:** DataTable gains `rowKey?: (row) => string`; when `splitHash(location.hash).params.get('row')` equals a
row's key, that row gets `bg-accent-50` and `aria-current="true"`, scrolls into view and takes focus once.
- Still missing and Reconciliation pass `rowKey = (r) => r.invoice_no`.
- [ ] **Step 1:** Implement. **Step 2:** Browser: from Ask, open `#missing?row=BE/6074`: that row is marked and
  focused. **Step 3:** Commit, then PLAN/CHANGELOG/AGENTS, push, PR "Ask: for the page you are on, with its sources".

---

## Phase H6: Motion that explains, and a cleaner visual system (branch `dakshan/motion-rules`)

Done when: one set of motion tokens in `index.css`, no looping or decorative motion left, dialogs and the More menu
enter and leave from their trigger, every animation stops under reduced motion (tested), and status always has text
and icon.

### Task H6.1: Tokens and removals

**Files:** `frontend/src/index.css`, `frontend/src/components/ui/Badge.jsx`, any component still using the removed
classes (`grep -rn "hero-glow\|animate-float\|data-reveal\|reveal-group\|animate-soft-pulse\|animate-pulse-glow\|pulse" frontend/src`)

- In `@theme`: `--ease-out`, `--ease-in-out`, `--dur-quick: 150ms`, `--dur-base: 200ms`, `--dur-slow: 250ms`,
  `--dur-exit: 160ms`. Use them in every transition and animation rule.
- `.stagger` steps become 30 ms (cap the delay at 150 ms). Use `stagger` only on lists that change after a filter
  (Today queue, Portfolio rows); remove it from page wrappers and Journey.
- Remove: `.hero-glow`, `[data-reveal]`, `.reveal-group`, `animate-float`, `animate-soft-pulse` (and `Badge`'s `pulse`
  prop), `animate-pulse-glow`, the `score-bar-in` replay on every render (bars animate only on first mount).
- `[data-guide]` pulse runs twice, then a steady outline.
- Page background: neutral `#F6F7F9` instead of `#F7F8F5`.
- [ ] **Step 1:** Implement. **Step 2:** `npm run build`; grep shows none of the removed names. **Step 3:** Commit.

### Task H6.2: Press, dialogs and the More menu

**Files:** `frontend/src/index.css`, `frontend/src/components/Shell.jsx`, `frontend/src/components/Ask.jsx`,
`frontend/src/components/Proof.jsx`

- `button:active:not(:disabled)` scales to 0.97 (keep the existing rule, use the tokens).
- `dialog[open]` and `[popover]:popover-open`: enter from `opacity: 0; transform: scale(.95)` via `@starting-style`
  in `--dur-base` with `--ease-out`; leave in `--dur-exit` (`transition-behavior: allow-discrete` on `display` and
  `overlay`). `transform-origin` = the trigger side (More menu: top left; Ask panel: right edge, slide 16 px instead
  of scale).
- On close, focus goes back to the opener (Ask, Ctrl K, Proof, More).
- A verified success (the green "done" toast, a closed case card) plays `animate-pop` once; the text stays.
- [ ] **Step 1:** Implement. **Step 2:** Browser: open and close each; focus returns. **Step 3:** Commit.

### Task H6.3: Reduced motion, last in the cascade

**Files:** `frontend/src/index.css`

- Move every `prefers-reduced-motion` rule into one block at the very end of the file:
  `*, ::before, ::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important;
  transition-duration: .01ms !important; scroll-behavior: auto !important; }` plus the explicit resets that exist today.
- [ ] **Step 1:** Implement. **Step 2:** Playwright with `reducedMotion: 'reduce'`: on `#today`, `#cases`, landing,
  `getComputedStyle(el).animationDuration` is `1e-05s` (or `0.01ms`) for an animated element, and Ctrl K and Ask open
  instantly. **Step 3:** Commit.

### Task H6.4 (optional): Row to detail continuity

**Files:** `frontend/src/App.jsx`, `frontend/src/components/CaseQueue.jsx`, `frontend/src/components/CaseDetail.jsx`

- Where `document.startViewTransition` exists and motion is allowed, wrap the case selection's hash change in it,
  with `view-transition-name: case-title` on the selected row's title and the detail `h2`. Skip silently elsewhere.
  Skip this task if it makes selection feel slower or breaks focus.
- [ ] **Step 1:** Implement. **Step 2:** Browser 1366 and 390. **Step 3:** Commit, then PLAN/CHANGELOG/AGENTS, push,
  PR "Motion only where state changes".

---

## Phase H7: Page fixes from the review (three PRs)

Each bullet is one commit with its own browser check. Backend changes get a test in `tests/test_data_pages.py`.

### H7a (branch `dakshan/page-fixes-records`): Still missing, IMS, Audit, Conversations

- **Still missing:** each row has "Who acts" (icon + text: Shop, Supplier, CA). The duplicate SGT/1088 links to
  `#reconcile?row=SGT/1088`, where both entries show (the original and the copy) with "The copy is never claimed".
- **IMS board:** the Decide panel shows the latest reply on that invoice's case (from its history), the current
  recommendation (from `ims.treatment`), and the existing reason field, required before saving. The saved event's text
  in the case history and Audit says "(simulated portal)".
- **Audit trail:** columns When · Who · Action · Invoice · Reason; filters by case (`?case=`, from H3.4's link) and by
  who; the fingerprint and hash per row move into an expandable row; one line under the title: what verifying shows
  (the history was not edited since export) and what it does not (that a figure is right).
- **Conversations:** when empty, one example marked "Example, recorded 30 Nov 2026, fictional": who spoke, to whom,
  the original words, how they were read, and the invoice link, together in one row.

### H7b (branch `dakshan/page-fixes-tools`): Vendor chase, Deadlines, 37A, E-way

- **Supplier page:** the open problem bills side by side (invoice, book GST, GSTR-2B GST, held) and the latest contact
  (when, which channel, what was said). No combined message: one message per case keeps one approval per text.
- **Deadlines:** each row: client · due date · rule card id and version · the action ("Prepare the return pack; you
  file on the portal"). A past date says "Due date has passed. Vouchsafe does not know if it was filed."
- **37A and notices:** a case that has a supplier GSTIN and tax shows "Check 37A for this bill" → `#notices?case=<id>`;
  the 37A form prefills from that case (visible, editable) and lists what the CA still checks.
- **E-way bill:** lead with one form "Is this e-way bill valid for this trip?" (number, generated on, distance,
  vehicle) that runs number format, validity and document age together and prints its result; the other checks sit
  in a `<details>` "Other e-way checks".

### H7c (branch `dakshan/page-fixes-settings`): Bill inbox samples, session line, Reconciliation chart

- **Bill inbox:** beside the guided samples, "A bill already reviewed" (opens its review with the human correction
  shown) and "A bill we haven't labelled" (from the synthetic accuracy set; no hint of the answer).
- **Session line:** on client pages the header shows client · period (`MM-YYYY`) · owner language (from H3.5's
  `saved_lang`), linking to `#settings`.
- **Reconciliation chart:** a `BarChart` of rows by status (existing component, with its data-table toggle); a bar
  filters the table (`?status=`); bars labelled with counts and the period.

Each H7 PR: PLAN/CHANGELOG/AGENTS, push, PR. Then the phase is done.

---

## Not in this plan

- A combined message to a supplier about several bills (needs a new approval shape in the agent graph).
- Impact's "active CA time vs waiting time" (needs the field run's measurements, PLAN Phase 5).
- Toggle-knob stretch, arc travel and rubber-banding: no existing control where they explain behaviour.
- Streaming Ask answers: the answer is one response; a single pending state is honest.
