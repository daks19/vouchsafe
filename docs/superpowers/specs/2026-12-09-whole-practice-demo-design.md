# Whole-practice demo: every client and every case works (design)

Date: 9 Dec 2026 · Owner: Dakshan · Status: draft for approval

## Why

The public demo reads as a scripted walk through one invoice. Portfolio lists 15 clients, but only Sri Lakshmi Agro
Traders opens; the other 14 are fixed status lists (`data/synthetic/portfolio.json`) marked "counted but not opened".
On top of that, the landing page's main button (three times), its phone preview, the demo guide and the Conversations
example all lead to one invoice, Chamundi Packaging CP/7781.

Dakshan's direction (9 Dec): build a production-ready product that highlights cases, not a project around a single
case. The final round needs a functional product for real CAs and shops, not a demo prototype. A judge opening the
public demo should see a CA's whole practice on a working day and be able to open any client and any case.

## Goals

1. Every client in the sample practice is a full workspace: its own profile, purchase register, GSTR-2B, suppliers,
   cases, owner view, return pack, reconciliation, audit trail and Ask. Every row on Today and Portfolio opens.
2. The practice looks mid-month: across clients, cases sit at different points (waiting for the owner, waiting on the
   shop, waiting on the supplier, with the CA, resolved, declined), each with a real history made by the agent's own
   actions.
3. The demo runs on the same code path a real CA's account uses (real-mode workspaces), so building it also exercises
   real mode.
4. Nothing in the presentation is tied to one case: the landing page leads into the CA's day across clients, and the
   demo guide picks its cases from live data.
5. Every client speaks its own language, offline, with translations that pass the number guard.

## Non-goals

- Real data, real messages or keys on the public demo (unchanged: offline, fictional, simulated portal).
- Uploading files or adding clients on the public demo.
- Bill photos for every client (see "Left to the builder").
- Re-theming (colours are decided later, separately).
- Changes to rule-card facts, `guard.py`, approval hashing, the public-host checks in `dashboard.py` `main()`, or the
  `Dockerfile`.

## Anti-goals (a failure even if it works)

- A second, demo-only code path for multi-client totals that drifts from real mode's.
- Clients that look full but have hard-coded numbers behind them (no fixed counts, no fake statuses).
- One regional language defaulting for everyone, or English silently shown where a language was promised.
- A public demo that is slow to start or runs out of memory on its host.
- A new hard-coded case ID in any flow, button or walkthrough.

## Constraints

- AGENTS.md rules hold: the LLM never computes, money is `Decimal`, unclear means null, prepare never file, label every
  simulation, every language, fictional data only, no rival names, plain short wording.
- The public demo (Render, Docker, offline) redeploys from `main`. It must start without keys and without network
  access to an AI service.
- Tests run offline. The existing Sri Lakshmi data and its tests (`data/synthetic/*.json`, `expected_matches.json`)
  stay valid; Sri Lakshmi remains one of the clients.
- Free AI tier only with fictional data (translations are recorded once, live, then replayed offline).

## Approaches considered

- **A · The demo is a sample CA account in real mode (chosen by Dakshan).** At start-up the demo builds real-mode
  workspaces (`workspaces.make_real_app`) for one fictional CA with 15 clients, each from its own generated data, with
  the demo-only actions switched on. Today and Portfolio come from real mode's existing cross-client code. Trade-off:
  the generator must become per-client, and the demo needs a no-password session; in return the demo and the product
  share one path.
- **B · Fifteen copies of today's demo app.** Each client gets a demo-mode `make_app`; new code adds up Today and
  Portfolio across them. Rejected: it duplicates real mode's cross-client totals (an anti-goal) for about the same
  generator work.
- **C · Keep one openable client, de-emphasise CP/7781.** Cheapest, but the 14 clients stay hollow. Rejected: it
  doesn't meet goal 1.

## Design

### 1. Per-client data (generator)

- `synth/generate.py` takes a client spec instead of its hard-coded Mysuru trader: trade name, city, state code,
  scheme, the shop's language, period (`102026`), a seed, and a list of problems to seed (each W1, W2 or W3 with its
  variant: not reported, amount differs, registration cancelled, plus how many clean matches).
- Suppliers come from a pool per region (fictional names, checksum-valid made-up GSTINs, `+91 90000 0xxxx`
  placeholders), mostly from the client's own state with a few interstate, so IGST and CGST/SGST both appear.
- Output: `data/synthetic/clients/<slug>/` with the same files a `data.Shop` reads today (`profile.json`,
  `books.json`, `gstr2b_102026.json`, `suppliers.json`, `expected_matches.json`, plus a `scenario.json` for today's
  date and cancellations). Generated once, committed, reproducible from the spec.
- The specs live in one file that replaces `portfolio.json`'s status lists (the 14 existing fictional clients and their
  cities and languages are kept; their fixed `statuses` lists go away). Sri Lakshmi keeps its current files and
  directory.
- Each generated client gets a test that the matcher finds exactly its seeded problems (the same check
  `expected_matches.json` does for Sri Lakshmi today).

### 2. The practice server

- New entry point used by `main()` when not `--real`: it builds `make_real_app` over a fresh temporary folder, creates
  one fictional CA ("Demo CA practice") and its 15 clients, and builds every workspace at start-up with `mode="demo"`
  (owner-approve, reply buttons, "A day passes", Reset and guard test stay available), `db=":memory:"`, offline
  classify and recorded translations.
- No sign-in on the demo: every request is treated as the sample CA (a fixed session set server-side, never a
  password). Sign-up, sign-in, adding clients, uploads and People linking are refused on the demo.
- `/api/mode` tells the frontend it is a real-mode practice that is also the sample (for example
  `{"mode": "real", "sample": true}`), so the frontend shows the real-mode multi-client shell plus the demo-only
  controls, landing page and guide, and hides account actions.
- `main()`'s public-host check is not changed: the demo branch is still "not `--real`", still offline.
- `--real` (the product) is unchanged: no sample CA is created there.

### 3. Mid-month at start-up

- Each client spec lists, per seeded problem, how far its case is moved at start-up, as agent actions (approve, a
  reply word, days passing, a CA decision), reusing `agent/demo.py`'s `drive` and `day_passes` building blocks.
- Target mix across the practice: roughly the spread `portfolio.json` shows today (some clients mostly resolved, some
  with several cases needing the CA), so Today has several decisions across several clients, not one shop.
- Reset puts every client back to its start-up state (not to "case opened").

### 4. Languages

- The recording script walks every client's opening drafts and any texts its start-up actions produce, in that
  client's language, and saves them with the existing recorded translations. Every recorded text must pass
  `guard.check()` against its English.
- A test fails if any client's start-up produces a text with no recording, so the demo never falls back to English
  without anyone noticing.

### 5. Presentation (nothing tied to one case)

- Landing page: the main button opens the CA's day (`#today`) across clients. The phone preview shows a different
  client's case for each language tab (Tamil, Hindi, Kannada, English), drawn from the recorded data.
- Today and Portfolio: every row opens its client; the "counted but not opened" wording goes.
- Demo guide: steps name a role and workflow ("a missing-bill case waiting for the owner") and pick the case from live
  `/api/today` data, across clients. Presenter cues stay; no case ID is written into the steps.
- Conversations' empty-state example and DEMO.md are rewritten to match.
- The paused judge challenge (stashed on 9 Dec) can return later on the same live-case picking.

## Phases (each a branch and a PR, each checked in the browser)

1. **Data:** spec file, per-client generator, 15 client folders, matcher tests per client. Done when every client's
   seeded problems are found and all existing tests pass.
2. **Server and frontend:** practice entry point, sample session, start-up actions, `/api/mode` flag, frontend shell for
   the sample practice, per-visitor copies. Done when every Today and Portfolio row opens a working client offline,
   two browsers clicking at once don't see each other's changes, Reset works, and the app runs on the deploy image
   within the host's memory.
3. **Languages and presentation:** recorded translations for all clients, landing page, guide, Conversations, DEMO.md.
   Done when no text falls back to English, the guide walks cases from at least three clients, and the public demo
   passes a click-through after merge.

## Calls made in the design (check these)

- **15 clients:** Sri Lakshmi plus the 14 already named in `portfolio.json`, with their cities and languages.
- **One demo date for all clients:** the scenario's 26 Nov 2026, so deadlines and "days left" agree across the practice.
- **Reset resets the whole practice**, not only the client on screen, so a judge or presenter always starts from the
  same mid-month state.
- **Each visitor gets their own practice** on the public demo: the first request without a demo session builds a
  fresh copy of the mid-month practice and sets a cookie for it, so two judges clicking at once never see each other's
  approvals. Copies expire after 2 hours idle, with a cap on live copies and on copies per IP per day; past the cap a
  visitor gets a plain "the demo is busy, try again in a few minutes" page. Fallback if a copy doesn't fit the host's
  memory (measured in phase 2): one shared practice that resets itself after 30 minutes with no clicks.
- **The stage demo runs the whole practice, live.** With `--live --channel telegram` (the presenter's laptop, one
  practice, no per-visitor copies) any client's approved message goes to the one demo chat, translated live into that
  client's language, and the phone holder answers by voice for whichever client the presenter opens. Real messages
  still go only to the demo chat.
- **`--lang`** keeps meaning Sri Lakshmi's language (the shop the live phone demo has used); every other client has its
  own fixed language from its spec.

## Left to the builder

- The exact spec file format and slug names; the supplier pools per region.
- How many problems each client gets (aim: 3 to 7 cases per client, about 60 across the practice).
- Whether workspaces are built in parallel at start-up.
- How the frontend separates "real" from "sample" in its page list.

## Risks to check early

- **Host memory and start time:** 15 workspaces, each with its own LangGraph agent, portal and database, per
  visitor copy. Measure one copy's memory and build time in phase 2 on the Docker image; set the cap from it, or take
  the shared fallback. Building a copy from a saved start-up state (rather than replaying every start-up action per
  visitor) is the builder's call.
- **Bill photos:** only Sri Lakshmi has sample bill photos and recorded readings. Other clients' bill inboxes start
  empty (or show "A bill already reviewed" where it exists).
- **Owner read-back lines** (`owner_lines.json`) must exist in every client's language.
- **Tests that assume one demo client** (`tests/test_today.py`, `test_workspaces.py`, `portfolio.sample_clients`).
