# Whole-practice demo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The public demo becomes a fictional CA practice of 15 clients where every client and every case opens and
works, instead of one shop and one invoice.

**Architecture:** Phase 1 makes the synthetic generator per-client and writes 14 new client folders beside Sri
Lakshmi's (same file shapes `data.Shop` already reads). Phase 2 serves them as real-mode workspaces under one
always-signed-in sample CA, a private copy per visitor. Phase 3 records every client's translations and removes the
single-case presentation.

**Tech Stack:** Python 3.12 (uv, pytest, FastAPI, LangGraph), React 19 + Vite + Tailwind 4.

**Spec:** `docs/superpowers/specs/2026-12-09-whole-practice-demo-design.md`

## Global Constraints

- All data fictional: made-up names, checksum-valid made-up GSTINs, phones `+91 90000 xxxxx`. No real business names.
- Money is `Decimal` (strings in JSON), two places, `ROUND_HALF_UP`; the LLM never computes a figure.
- Every language: each client speaks its own language; nothing defaults to one regional language.
- Sri Lakshmi's files in `data/synthetic/` and every existing test stay unchanged and green.
- Don't touch rule-card facts, `guard.py`, approval hashing, `dashboard.py` `main()`'s public-host checks, `Dockerfile`.
- No rival names or rival research in the repo, commits or PRs. No AI attribution in commits or PRs.
- One branch and one PR per phase (`dakshan/whole-practice` for phase 1); stage files by name; every PR updates
  PLAN.md (Progress log) and CHANGELOG.md `[Unreleased]`.
- Checks before every PR: `uv run pytest -q`, `cd frontend && npm test && npm run build`, a browser click-through.

## Review Focus

1. **Refactoring the generator silently changes Sri Lakshmi's data** (every demo figure and 500 tests rest on it):
   Task 1 pins it with a test that regenerates seed 7 and compares to the committed files.
2. **A seeded W2 problem that opens no case** because the supplier isn't late yet on 26 Nov 2026: Task 3 asserts the
   case count per workflow, not just matcher statuses.
3. **Wrong tax heads for interstate suppliers** (CGST/SGST where IGST belongs, or the reverse): Task 2 asserts heads
   against supplier state for every book row.
4. **GSTIN collisions across clients** (two clients' suppliers or buyers sharing a GSTIN would mix cases in phase 2):
   Task 3 asserts every GSTIN in the practice is unique and checksum-valid.
5. **A W3 client with nothing exposed** (cancelled supplier whose bills all predate the cancellation): Task 2 asserts
   the cancelled supplier has at least one bill dated on or after its cancellation date.

---

## Phase 1: Per-client data (branch `dakshan/whole-practice`)

### Task 1: Generator helpers take the buyer's state and period, with Sri Lakshmi pinned

**Files:**
- Modify: `src/gstagent/synth/generate.py` (`_taxes`, `_gstr2b_json`, `to_portal`'s `pos` and `supprd`)
- Test: `tests/test_synth_practice.py` (new)

**Interfaces:**
- Produces: `_taxes(txval: Decimal, rate: Decimal, supplier_state: str, buyer_state: str = BUYER_STATE) -> dict`,
  `_gstr2b_json(buyer_gstin: str, records: list[dict], period: str = PERIOD) -> dict`; `generate(seed)` unchanged.

- [ ] **Step 1: Write the characterisation test**

```python
SAMPLE_FILES = ["profile.json", "suppliers.json", "books.json", "gstr2b_102026.json",
                "gstr1a_event.json", "ewb.json", "expected_matches.json"]

def test_seed_7_still_writes_the_sample_shop(tmp_path):
    generate.write(tmp_path, seed=7)
    for name in SAMPLE_FILES:
        assert json.loads((tmp_path / name).read_text()) == data.load_json(name), name
```

- [ ] **Step 2: Run it on the unchanged generator**

Run: `uv run pytest tests/test_synth_practice.py -q`
Expected: PASS. If it fails, the committed files were edited by hand: compare only the files that pass, list the others
in the test's docstring with the reason, and stop to tell Dakshan before changing the generator.

- [ ] **Step 3: Add the `buyer_state` / `period` parameters** with today's values as defaults; `to_portal` keeps using
  the module constants when called from `generate()`.

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q`
Expected: all pass (506 + 1).

- [ ] **Step 5: Commit** `src/gstagent/synth/generate.py tests/test_synth_practice.py` — "Generator: buyer state and period as parameters; sample shop pinned"

### Task 2: `generate_client(spec)` writes one client's folder

**Files:**
- Create: `src/gstagent/synth/practice.py`
- Test: `tests/test_synth_practice.py`

**Interfaces:**
- Consumes: Task 1's `_taxes`, `_gstr2b_json`, `_pan`, `_j`; `gstin.build`; `language.STATE_LANGUAGE`.
- Produces:
  - `KINDS = ("portal_only", "not_filed_will_file", "not_filed_silent", "amount_mismatch", "cancelled")`
  - `REGION_SUPPLIERS: dict[str, list[tuple[str, str, int]]]` — state code → 8 fictional (name, PAN holder letter,
    default rate) per state used in the spec file, rates drawn from 5, 12 and 18
  - `generate_client(spec: dict) -> dict[str, object]` — file name → content, the same file set as `generate()` minus
    `ewb.json`, plus `scenario.json`
  - `write_client(spec: dict, root: Path) -> Path` — writes `root / spec["slug"]`, returns that folder
  - CLI: `uv run python -m gstagent.synth.practice` reads `data/synthetic/practice.json`, writes every client to
    `data/synthetic/clients/<slug>/`, skipping entries that have a `folder` (Sri Lakshmi's existing files)

A spec is:

```json
{"slug": "kaveri-textiles", "trade_name": "Kaveri Textiles", "legal_name": "S. Murugan (proprietor)",
 "city": "Erode", "state_code": "33", "scheme": "regular_monthly", "language": "ta-IN",
 "receiver": "Selvi (receives goods at the shop)", "seed": 101, "clean": 8,
 "problems": ["portal_only", "not_filed_will_file", "amount_mismatch", "not_filed_will_file", "portal_only"]}
```

Rules the code follows (the spec pins these):
- Buyer GSTIN `gstin.build(state_code, _pan(...))`; `profile.preferred_language = spec["language"]`, `holder_type`
  "individual", `income_kind` "business", `prior_year_turnover` from the seed, phone `+91 90000 1<nn>00`.
- 10 suppliers: 8 from `REGION_SUPPLIERS[state_code]`, 2 interstate from neighbouring pools; each supplier's
  `language = STATE_LANGUAGE[its state]`, `filing` "monthly", phone `+91 90000 1<nn><mm>`.
- `clean` matched bills spread over suppliers not used by problems, dated October 2026.
- `portal_only`: a portal record with no book row (W1). `not_filed_will_file`: book row, no portal record, plus the
  record in `gstr1a_event.json` (all such problems of one client use one supplier, as Sri Lakshmi's two do).
  `not_filed_silent`: book row only. `amount_mismatch`: portal taxable value differs from the book's (W2).
  `cancelled`: one supplier with 2 bills dated after 2026-07-01, its GSTIN in `scenario.json` `cancelled`.
- `scenario.json`: `{"period": "102026", "today": "2026-11-26", "receiver": spec["receiver"], "cancelled": [gstin,
  "2026-07-01"] or null, "workflows": ["W1", "W2", "W3"], "real": false}`.
- `expected_matches.json` in the same shape as Sri Lakshmi's (`books`, `portal_only`).

- [ ] **Step 1: Write the failing tests** (one spec literal in the test file, the example above plus a `cancelled`)

```python
def test_client_files_and_profile():
    files = practice.generate_client(SPEC)
    assert set(files) == {"profile.json", "suppliers.json", "books.json", "gstr2b_102026.json",
                          "gstr1a_event.json", "scenario.json", "expected_matches.json"}
    assert files["profile.json"]["gstin"][:2] == "33"
    assert files["profile.json"]["preferred_language"] == "ta-IN"
    assert files["scenario.json"]["today"] == "2026-11-26" and files["scenario.json"]["real"] is False

def test_same_spec_same_files():
    assert json.dumps(practice.generate_client(SPEC), default=str) == json.dumps(practice.generate_client(SPEC), default=str)

def test_tax_heads_follow_supplier_state():
    files = practice.generate_client(SPEC)
    state = {s["gstin"]: s["state_code"] for s in files["suppliers.json"]}
    for b in files["books.json"]:
        intra = state[b["supplier_gstin_raw"]] == "33"
        assert (Decimal(b["igst"]) == 0) == intra and (Decimal(b["cgst"]) == Decimal(b["sgst"]))

def test_cancelled_supplier_has_exposed_bills():
    files = practice.generate_client(SPEC_W3)
    ctin, since = files["scenario.json"]["cancelled"]
    assert any(b["supplier_gstin_raw"] == ctin and b["invoice_date"] >= since for b in files["books.json"])
```

- [ ] **Step 2: Run to see them fail**

Run: `uv run pytest tests/test_synth_practice.py -q`
Expected: FAIL, `practice` module missing.

- [ ] **Step 3: Implement `practice.py`** as above; `generate_client` uses `random.Random(spec["seed"])` only.

- [ ] **Step 4: Run to see them pass**

Run: `uv run pytest tests/test_synth_practice.py -q`
Expected: PASS.

- [ ] **Step 5: Commit** `src/gstagent/synth/practice.py tests/test_synth_practice.py` — "Generator: one client from a spec"

### Task 3: The practice spec, 14 client folders, and per-client case tests

**Files:**
- Create: `data/synthetic/practice.json`, `data/synthetic/clients/<slug>/*` (generated by the CLI, committed)
- Test: `tests/test_practice_data.py` (new)

**Interfaces:**
- Consumes: Task 2's CLI and `KINDS`; `data.Shop`, `matcher.reconcile`, `agent.cases.from_matches`,
  `agent.cases.period_start`, `rules.RuleBook`.
- Produces: `data/synthetic/practice.json` — a list of 15 entries: Sri Lakshmi as `{"slug": "sri-lakshmi",
  "folder": "."}` first, then the 14 clients of `portfolio.json` in its order, with its `name`, `city`, `state_code`,
  `scheme`, `lang`. Their `problems` come from `portfolio.json`'s `workflows` list, mapped W1 → `portal_only`,
  W3 → `cancelled`, and W2 cycling `not_filed_will_file`, `amount_mismatch`, `not_filed_silent` in that order.
  `seed` = 101 + index; `clean` = 6 + (seed % 5); receivers are fictional first names with "(receives goods at the
  shop)". Phase 2 reads `practice.json`; `portfolio.json` stays until then.

- [ ] **Step 1: Write the spec file and generate the folders**

Run: `uv run python -m gstagent.synth.practice`
Expected: 14 folders under `data/synthetic/clients/`, each with the 7 files.

- [ ] **Step 2: Write the per-client tests** (parametrised over `practice.json` entries except Sri Lakshmi)

```python
def test_matcher_finds_every_seeded_problem(spec):            # same checks as tests/test_matcher.py, per client
def test_cases_follow_the_spec(spec):
    shop = data.Shop(CLIENTS / spec["slug"])
    records = data.portal_records_from_2b(shop.gstr2b())
    ms = reconcile(shop.books(), records, RULES, period_start(shop.period))
    workflows = Counter(c["workflow"] for c in from_matches(ms, shop.books(), records, shop.period, shop=shop))
    want = Counter({"portal_only": "W1", "cancelled": None}.get(k, "W2") for k in spec["problems"] if k != "cancelled")
    assert workflows == want
    assert len(shop.cancellations) == spec["problems"].count("cancelled")
def test_every_gstin_in_the_practice_is_valid_and_unique():   # buyers and suppliers of all 15 clients
```

- [ ] **Step 3: Run them**

Run: `uv run pytest tests/test_practice_data.py -q`
Expected: PASS for 14 clients. A failure in `test_cases_follow_the_spec` means a seeded problem doesn't open a case on
26 Nov 2026: fix the generator rule (dates, filing), not the test.

- [ ] **Step 4: Full suite**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit** `data/synthetic/practice.json data/synthetic/clients tests/test_practice_data.py` — "Sample practice: 14 generated clients with their own problems"

### Task 4: Phase 1 PR

**Files:** `PLAN.md` (Progress log entry), `CHANGELOG.md` (`[Unreleased]` → Added), the spec and this plan.

- [ ] **Step 1:** Progress log: what was built, that the demo doesn't use the folders yet (phase 2), what's unverified.
- [ ] **Step 2:** Commit the generator, tests, `practice.json`, `data/synthetic/clients/`, docs (staged by name).
- [ ] **Step 3:** Push `dakshan/whole-practice`, open the PR, report to Dakshan; he merges.

---

## Phase 2: The practice server (branch `dakshan/practice-server`)

**Probe result (9 Dec, local):** 15 demo workspaces with every case opened: 1.0 s, about 17 MB on top of a 127 MB
process. A private practice per visitor is affordable; the shared fallback is not needed.

**State paths, measured** (default answers: approve, the scripted "never ordered" reply, a day passes, the CA's
`DEMO_CHOICE`): W1 approval > reply > approval > ca > resolved; W2 approval > supplier (3 days) > approval > ca >
resolved (a will-file supplier resolves on the first day once day_passes is per shop); W3 approval > ca > resolved.
Declining the first draft gives "declined" on every workflow. W1 never waits on a supplier and W3 never waits on a
reply, so `portfolio.json`'s made-up statuses map to how far a case is moved, not to a status.

**Merge order:** this PR changes the public demo; the landing page, demo guide and Conversations still link to the
sample's fixed case ids, which phase 3 removes. Phase 2's PR is opened for review but merged together with phase 3.

### Task 5: Start-up targets and a per-shop day

**Files:** Modify `data/synthetic/practice.json`, `src/gstagent/agent/demo.py` (`day_passes`).
Create `src/gstagent/practice.py`. Test `tests/test_practice_server.py` (new).

**Interfaces:**
- Produces: each client spec in `practice.json` gains `"start": [..]`, same length as `problems`, values from
  `START = ("new", "asked", "with_ca", "resolved", "declined")`, mapped from `portfolio.json` statuses:
  waiting_approval → new, waiting_reply / waiting_supplier → asked, waiting_ca → with_ca, resolved → resolved,
  declined → declined. Sri Lakshmi has no `start`: its cases begin fresh.
- Produces: `practice.start_up(ws: TestClient, spec: dict, lang: str) -> None` in `src/gstagent/practice.py`: matches
  problems to cases per workflow (W1 by sorted case id, W2 by bill id, W3 the one cancellation), then moves each case
  through the workspace's own endpoints (approve with the shown hash, reply, day, decide), stopping when the case ends.
- `demo.day_passes`: for any `W2:` case, posts `supplier-files-gstr1a` with the case's own `ctin` (the shop's portal
  answers 404 unless that supplier has a pending filing). Drops the `W2:B029/B030` and `FILES_GSTR1A` hard-code.

- [ ] Tests: `test_start_up_reaches_each_target[slug]` for all 14 clients: after `start_up`, each case's status is in
  `{new: {waiting_approval}, asked: {waiting_reply, waiting_supplier, waiting_ca}, with_ca: {waiting_ca, resolved},
  resolved: {resolved}, declined: {declined}}[start]`; `test_will_file_supplier_files_on_day_one` (a will-file case,
  approve, one day → resolved or waiting approval for the CA hand-off, not still waiting on the supplier).
- [ ] RED, implement, GREEN; full suite (the sample's existing W2 day tests must stay green). Commit.

### Task 6: The practice app

**Files:** Modify `src/gstagent/workspaces.py`, `src/gstagent/accounts.py`. Test `tests/test_practice_server.py`.

**Interfaces:**
- `make_real_app(..., practice: list[dict] | None = None, sample_lang: str | None = None)`. With `practice`:
  - client kinds: `"sample"` (Sri Lakshmi, `data.SAMPLE`) and `"practice:<slug>"` (`data.DEFAULT_DIR/clients/<slug>`);
    both are fictional, so `ai_ok` is true for them.
  - `space_for` builds `workspace(mode="demo", db=":memory:", lang=<sample_lang for the sample, else the profile's>,
    ...)`, then runs `practice.start_up` for practice clients.
  - `POST /api/demo/start`: makes a visitor (`Store.add_visitor() -> int`: a user with a random `@demo.invalid`
    email and no usable password) with the 15 clients in `practice.json` order, starts its session. Limits:
    `MAX_PRACTICES = 12` live; when full, the practice idle longest is dropped if idle over 15 min, else 503 "The demo
    is busy. Try again in a few minutes."; `PER_IP = 10` new practices per IP per day (429).
  - Idle practices (no request for `IDLE = 2 h`) are dropped when a new one starts: their workspaces closed and
    removed, then `Store.drop_user(user_id)` deletes the user, sessions and clients.
  - `POST /api/demo/reset`: drops this visitor's workspaces; each rebuilds with its start-up on next use.
  - `my_clients` opens every client's workspace (all fictional, offline), and Today/Portfolio use the demo date
    `2026-11-26`.
  - `/api/mode` → `{"mode": "real", "sample": true, "signup_code": false}`.
  - Refused with 403 "The sample practice can't be changed.": sign-up, sign-in, add client, uploads, reporting a
    cancellation, People unlink, add sample.
- `dashboard.main()`: the not-`--real` branch builds `make_real_app(<temp dir>, functools.partial(make_app,
  live_llm=a.live), practice=<practice.json>, sample_lang=a.lang)`. The public-host checks are not touched.

- [ ] Tests: `test_start_gives_a_practice_of_15`, `test_two_visitors_never_share_clicks`,
  `test_every_client_opens`, `test_today_spans_the_practice_on_the_demo_date`, `test_account_actions_refused`,
  `test_reset_restores_start_up`, `test_full_demo_drops_the_idlest_or_says_busy`, `test_idle_practice_is_dropped`.
- [ ] RED, implement, GREEN; full suite. Commit.

### Task 7: Frontend for the sample practice

**Files:** Modify `frontend/src/App.jsx`, `frontend/src/api.js`, the account menu component.

- `load()`: `getMode()`; with `sample`, a 401 from `getMe()` calls `POST /api/demo/start`, then `getMe()` again.
- `account.sample = true`: Workspace keeps the demo extras (demo controls, guard test, guide button) as when
  `!account`; the account menu shows "Sample practice (fictional)" and "Reset the practice" instead of sign out, add
  client, files and People; no "Welcome, add a client" screen. Pages get `demo={!real || sample}`. No page → Landing.
- [ ] `npm test` and `npm run build`; click through in the browser: Today lists several clients' cases, open a case
  in three different clients, approve one, Reset the practice, Portfolio rows all open, a second browser tab in a
  private window sees its own practice. No console errors. Commit.

### Task 8: The stage demo on the practice

`--channel telegram` (presenter's laptop): one shared practice (no per-visitor copies; `/api/demo/start` returns the
one practice). Workspaces deliver W1 voice messages to the demo chat as today (`shop_only`). The practice app polls
Telegram once; a reply from the demo chat goes to the case waiting for a reply whose draft was approved most
recently (each workspace's `on_message`). Test with the fake Telegram module the workspaces tests use:
`test_stage_reply_reaches_the_latest_asked_case`.

### Task 9: Phase 2 review and PR

Whole-branch review (fresh reviewer), fixes with failing tests first, PLAN.md and CHANGELOG.md, PR opened and held
for phase 3.

## Phase 3: Languages and presentation (branch `dakshan/practice-languages`, on top of phase 2)

**Inventory (9 Dec):** driving every case of every client down each path (default answers, "arrived", "still
coming") asks for 84 texts with no recording, in 10 languages; owner-view lines already cover all 10. The walk takes
18 s. Fixed case links left: `Landing.jsx` (`FIRST_CASE`, 3 buttons, the phone preview), `DemoGuide.jsx` (W1, W2, W3
constants), `pages/data.jsx` Conversations example.

### Task 10: Every practice text recorded

**Files:** `src/gstagent/practice.py`, `src/gstagent/agent/demo_translations.json`, `tests/test_practice_server.py`.

- `practice.walk(translate: Callable[[str, str], str], sample_langs: Iterable[str]) -> None`: builds each client's
  workspace with `translate`, drives every case down the three paths. Sri Lakshmi is walked in each of `sample_langs`
  (the demo's `--lang` can be any language).
- `uv run python -m gstagent.practice --record`: walks with a translate that records misses, translates each with
  `language.translate` (live; figures and IDs masked; fictional data only), keeps it only if `guard.check(text,
  [english])` passes, and adds it to `demo_translations.json`. Prints what it could not record.
- Test `test_every_practice_text_is_recorded`: the walk with a translate that fails on a miss finds none, for every
  language Sri Lakshmi can be served in.

### Task 11: Nothing tied to one case

**Files:** `frontend/src/components/Landing.jsx`, `DemoGuide.jsx`, `pages/data.jsx` (Conversations), `docs/DEMO.md`.

- Landing: the main buttons open `#today` ("Open the CA's day"). The phone preview's language tabs each show a
  different client's real first message in that language, from a new `GET /api/demo/samples` (one W1 question per
  language from the visitor's practice, translated; read only).
- Demo guide: steps name a role and workflow; each step's case is picked from `/api/today` (first case of that
  workflow waiting on the CA, from a different client per step), opened with `#case/<client>/<case>`.
- Conversations' empty state: no example invoice; it points to Today.
- `docs/DEMO.md`: the walkthrough follows Today across clients.
- Click-through: landing → Today → three clients' cases via the guide; each language tab shows its own client.

### Task 12: Review, then both PRs

Fresh whole-branch review; fixes with failing tests first; PLAN.md and CHANGELOG.md; PR on top of #92; merge #92 then
this one; click through the public demo after deploy.
