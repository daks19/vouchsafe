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

## Phase 2: The practice server (branch `dakshan/practice-server`) — tasks detailed after phase 1 merges

Outline, so phase 1's shapes fit what comes next:

1. **Memory and start-time probe (first, decides the rest):** build 15 workspaces (`make_app(mode="demo")` per client
   folder) in one process on the Docker image; record RSS and seconds. Sets the per-visitor cap, or picks the shared
   fallback (spec, "Calls made").
2. **`practice.make_practice_app(var: Path, workspace) -> FastAPI`** in `src/gstagent/practice.py`: wraps
   `workspaces.make_real_app` with a sample CA and the 15 clients (`kind: "practice"`, `shop_of` → its folder), every
   workspace `mode="demo"`, sign-up/sign-in/upload/add-client/People refused; `/api/mode` → `{"mode": "real",
   "sample": true}`. `main()` uses it in the `else:` branch only.
3. **Per-visitor copies:** cookie `vs_demo`; copies expire after 2 h idle; caps from the probe; "busy" page past them.
4. **Mid-month start:** `practice.json` gains `start` per problem (approve / reply word / days / CA decision) to reach
   the spread of `portfolio.json`'s `statuses`; `agent/demo.py`'s `day_passes` reads each shop's `gstr1a_event.json`
   instead of the hard-coded `W2:B029`/`W2:B030` and `FILES_GSTR1A`. Reset restores the start state for all clients.
5. **Frontend:** `getMode().sample` shows the multi-client shell plus demo controls, guide and landing; hides account
   actions. Today and Portfolio lose "counted but not opened"; `portfolio.json` and `sample_clients` are removed.
6. **Stage mode:** with `--live --channel telegram`, one shared practice; any client's approved message goes to the
   demo chat, translated live.

Done when: every Today and Portfolio row opens offline; two browsers don't see each other's clicks; Reset works; the
deploy image runs within the host's memory.

## Phase 3: Languages and presentation (branch `dakshan/practice-languages`) — detailed after phase 2

1. Extend the translation recorder to walk every client's start-up texts in its language; a test fails on any text
   without a recording; each recording passes `guard.check()`.
2. Landing: main button → `#today`; the phone preview shows a different client per language tab.
3. Demo guide: steps name a role and workflow, pick cases from `/api/today` across clients; no case IDs in steps.
4. Conversations empty-state example and `docs/DEMO.md` rewritten; the stashed judge challenge reworked on live cases.
5. Public demo click-through after merge.
