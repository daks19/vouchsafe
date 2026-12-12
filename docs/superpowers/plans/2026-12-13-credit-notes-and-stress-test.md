# Credit-note cases and Stress test Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A demo-only "Try to break it" panel that shows recovery step by step, a correct sign for credit notes in
every total, and a W4 credit-note case that ends in the CA's IMS click with a rupee reduction per tax head.

**Architecture:** Faults live in a new `stress.py` (what each button does, when it is valid, its five lines) wired
into `dashboard.py` by one endpoint; it reuses the agent's existing retry, hand-off and hash checks. The sign fix is
in the shared `readback.items` / `credit.breakdown`, so every page moves together. W4 is a new branch of the
existing LangGraph (`graph.py`) that reuses `message()`, `approve`, `handoff_draft`, `ca_decide` and `ca_ims`.

**Tech Stack:** Python 3.12, FastAPI, LangGraph + SQLite checkpointer, pytest; React 19 + Vite + Tailwind 4.

**Spec:** `docs/superpowers/specs/2026-12-12-credit-notes-and-break-it-design.md`

## Global Constraints

- Work on branch `dakshan/credit-notes` (from `origin/main`), in its own worktree.
- Commit or push only when Dakshan asks; no `Co-Authored-By` or AI attribution in any commit.
- Money is `Decimal`; dates are `date` inside models. Amounts in API answers are strings (`credit.jsonable`).
- Every outward action waits for approval; an approval counts only with the hash of the exact text shown.
- Every simulated portal answer keeps `X-Simulated: true` and `_simulated`; every fault line says `SIMULATED`.
- Tests run offline; no LLM, Sarvam or Telegram call in tests.
- Owner-facing text goes out in the owner's language via `message()`; never hard-code a regional language.
- Stress test: demo mode only (`/api/demo/*` returns 404 in real mode); acts only on the caller's workspace.
- W4 for real clients only when `W4_REAL=1`; default off.
- Plain, short words in anything the owner or CA reads. No new features beyond the spec.

## Review Focus

1. A typed partial amount that is negative, above that head's GST, not a number, or with more than 2 decimals →
   the decision is refused with a reason and nothing reaches IMS. (Task 4 test `test_w4_amounts_are_checked`)
2. A stress button sent for a case whose state no longer fits (stale page) → 409, the case unchanged. (Task 1 test
   `test_stress_button_refused_when_state_does_not_fit`)
3. Restart while a case waits for approval → the same hash still approves it. (Task 1 test
   `test_restart_keeps_the_waiting_approval`)
4. An IGST-only credit note, and one with a zero head → reduction computed per head, no head goes wrong.
   (Task 2 test `test_credit_note_reduces_per_head`)
5. A fault must never outlive its button press or reach another case. Each button arms and triggers in the same
   request, and disarms in `finally`. (Task 1 test `test_fault_never_lingers`)

---

### Task 1: Stress test backend

**Files:**
- Create: `src/gstagent/stress.py`
- Modify: `src/gstagent/dashboard.py` (workspace setup near line 226–300: wrap `classify`, `translate`, `deliver`;
  demo `db` default; new endpoints), `src/gstagent/mock_gstn/app.py` (refuse-next-save event)
- Test: `tests/test_stress.py`

**Interfaces:**
- Produces: `stress.FAULTS: dict[str, Fault]` with keys `ai_down`, `send_fails`, `portal_refuses`,
  `supplier_silent`, `unclear_twice`, `restart`, `number_changed`, `text_changed`, `approve_twice`.
  `stress.available(view: dict) -> list[dict]` → `[{"id", "label", "what"}]` for the faults valid now.
  `stress.Armed` — a small mutable holder `{"fault": str | None}` the wrappers read.
- Endpoints: `GET /api/demo/stress/{cid}` → `{"buttons": [...]}`; `POST /api/demo/stress/{cid}` body
  `{"fault": str}` → `{"lines": {"tried", "failed", "caught_by", "recovered", "recorded"}, "case": <case view>}`.
  Both 404 in real mode; POST 409 when the fault is not in `available(view)`.
- Mock portal: `POST /mock-gstn/events/refuse-next-save` → the next `/mock-gstn/ims/save` answers 503
  `{"_simulated": ..., "error": "Portal busy (SIMULATED)"}` once.

Fault → valid when → what the button does in one request:

| id | valid when | does |
|---|---|---|
| ai_down | waiting `reply` | arm, post the case's demo reply (`"Arrived"`), the classify wrapper raises `LLMError`; case becomes `needs_retry` |
| send_fails | waiting `approval` with action `message` | arm, approve with the shown hash; deliver wrapper raises; case `needs_retry`, outbox unchanged |
| portal_refuses | waiting `ca_decision` with `pending` in options | refuse-next-save, decide `pending` with reason "Stress test"; `ims.save_failed`, case waits for the CA again |
| supplier_silent | W2 waiting `event` | three `day_passed` answers with no supplier filing; case ends at the CA hand-off approval |
| unclear_twice | waiting `reply` | reply "Let me check" up to `MAX_ASKS` times; case reaches the hand-off |
| restart | any case not ended | `agent.close()`, reopen `Agent` on the same db file; case view identical |
| number_changed | waiting `approval` and `graph.guard_demo` returns non-None | run `guard_demo`; nothing changes |
| text_changed | waiting `approval` | call the approve route's check with the hash of the text with one word changed; refused (409 path), still waiting |
| approve_twice | waiting `approval` | approve once (real), approve again with the same hash; second refused; outbox grew by at most one |

Each result's `recorded` is the last case-history line(s) the step produced, and every press adds a dashboard note
`{"kind": "stress.simulated", "summary": "SIMULATED: <failed text>"}` to that case's notes (`s["notes"]`).

- [ ] **Step 1: Write failing tests** in `tests/test_stress.py` with a demo `TestClient` over `workspace(mode="demo")`:

```python
def test_ai_down_fails_then_try_again_recovers(client, reply_case):
    r = client.post(f"/api/demo/stress/{reply_case}", json={"fault": "ai_down"}).json()
    assert "SIMULATED" in r["lines"]["failed"] and r["case"]["status"] == "needs_retry"
    assert client.post(f"/api/cases/{reply_case}/retry").status_code == 200

def test_send_fails_sends_nothing(client, approval_case):
    before = len(client.get(f"/api/cases/{approval_case}").json()["outbox"])
    client.post(f"/api/demo/stress/{approval_case}", json={"fault": "send_fails"})
    assert len(client.get(f"/api/cases/{approval_case}").json()["outbox"]) == before

def test_approve_twice_runs_once(client, approval_case): ...   # outbox grows by exactly 1; second refused
def test_text_changed_is_refused_and_case_still_waits(client, approval_case): ...
def test_portal_refuses_returns_case_to_ca(client, ca_case): ...  # timeline has ims.save_failed; waiting ca_decision
def test_supplier_silent_hands_to_ca(client, w2_case): ...
def test_restart_keeps_the_waiting_approval(client, approval_case): ...  # same sha256 approves after restart
def test_stress_button_refused_when_state_does_not_fit(client, approval_case):
    assert client.post(f"/api/demo/stress/{approval_case}", json={"fault": "ai_down"}).status_code == 409
def test_fault_never_lingers(client, reply_case, other_reply_case): ...  # after ai_down + retry, other case's reply reads fine
def test_stress_is_demo_only(real_client, any_case):
    assert real_client.get(f"/api/demo/stress/{any_case}").status_code == 404
```

- [ ] **Step 2: Run** `uv run pytest tests/test_stress.py -q` — Expected: FAIL (no `/api/demo/stress`).
- [ ] **Step 3: Implement `stress.py`, the wrappers, the demo db file and the endpoints.** Wrappers wrap the
  callables passed into `Agent(...)`: if `armed["fault"]` names them, raise (`LLMError("SIMULATED: the AI service is
  down")` / the channel's error `TelegramError("SIMULATED: the message did not send")`). Always pass a deliver wrapper:
  its no-fault result is the real `deliver(item)` or `"simulated channel"`. Demo `db`: a file under
  `tempfile.mkdtemp()` per workspace instead of `":memory:"`, so `restart` reopens real checkpoints. Arm and trigger
  in one request, disarm in `finally`.
- [ ] **Step 4: Run** `uv run pytest tests/test_stress.py -q` — Expected: PASS. Then `uv run pytest -q` — Expected: no new failures.

### Task 2: Credit-note sign in every total

**Files:**
- Modify: `src/gstagent/readback.py:33-71` (`items`), `src/gstagent/credit.py:39-103` (`breakdown`),
  `src/gstagent/gstr3b.py` (4(A)(5) note text only)
- Test: `tests/test_credit_notes_sign.py`; update existing tests and fixtures whose totals move.

**Interfaces:**
- Consumes: case views; a W4 case's facts after the CA's IMS save carry `reduced: {"igst","cgst","sgst","cess"}`
  (strings) and its `outcome` (Task 4). Before Task 4 exists, no W4 cases.
- Produces:
  - `readback.items` never puts a CRN bill in the matching list `ok`. It adds an item
    `{"kind": "credit_note", "case": c | None, "key": "ctin|inum", "state": "waiting" | "reduced", "heads": {h: Decimal}}`
    per credit note in GSTR-2B: `reduced` with the CA's `reduced` heads for a W4 case the CA accepted;
    `reduced` with the note's full GST per head when there is no W4 case (no action counts as accepted, the way
    GSTR-2B nets it); `waiting` (claim unchanged) for an open W4 case or one kept Pending; nothing for one rejected.
  - `credit.breakdown(...)["ready"]`: `igst`/`cgst`/`sgst`/`cess` = invoices minus `reduced` heads (may be negative);
    `ready["list"]` gains one line per reduced note with negative `book_gst`; new key
    `"credit_notes": {"waiting": _bucket(...), "reduced": _bucket(...)}`.
  - `readback.items` signature gains `portal: dict[str, PortalRecord]` as 4th argument; update every caller
    (`grep -rn "readback.items\|items(" src/gstagent`).

- [ ] **Step 1: Write failing tests** (build matches/bills/portal by hand, as existing credit tests do):

```python
def test_invoice_adds_to_ready(): ...               # one INV, igst 180 -> ready igst == Decimal("180")
def test_credit_note_with_no_case_is_subtracted(): ...  # INV cgst/sgst 75 each + CRN 75/75 -> ready cgst == 0
def test_credit_note_accepted_with_zero_reduction(): ...  # reduced all 0 -> ready unchanged by the CRN
def test_credit_note_partial_reduction(): ...       # reduced cgst 30, sgst 30 -> ready cgst == 45
def test_credit_notes_above_invoices_give_negative_net(): ...  # ready igst == Decimal("-100")
def test_credit_note_reduces_per_head(): ...        # IGST-only CRN reduces igst only; cgst/sgst untouched
def test_waiting_credit_note_leaves_claim_and_is_listed(): ...  # credit_notes["waiting"]["gst"] == Decimal("150")
def test_hf_cn_07_no_longer_raises_ready_to_claim():
    # the sample shop: Ready to claim falls by 150 versus origin/main's figure, not rises
```

- [ ] **Step 2: Run** `uv run pytest tests/test_credit_notes_sign.py -q` — Expected: FAIL.
- [ ] **Step 3: Implement** in `readback.items` and `credit.breakdown`; GSTR-3B 4(A)(5) note says "Ready to claim,
  after credit notes" and lists the reduced notes. Return pack and Owner wording for `credit_notes.waiting`:
  "Credit note waiting for a decision: may reduce credit by ₹X".
- [ ] **Step 4: Run** `uv run pytest -q` — update every
  test and fixture whose figure moved because of HF/CN/07, each to the new right figure (never loosen an assert).
  Expected: all pass.

### Task 3: Rule card `itc.credit_note`

**Files:**
- Create: `src/gstagent/rules/cards/itc.credit_note@1.yaml`, `src/gstagent/rules/cards/itc.credit_note@2.yaml`
- Modify: `src/gstagent/rules/logic.py` (new function registered like the others), and `ims.treatment@2.yaml`
  only if its citation is found wrong (then add `ims.treatment@3` with the corrected citation; never edit @2's facts).
- Test: card examples run by the existing card test; plus `tests/test_rules.py::test_credit_note_card_versions`.

**Interfaces:**
- Produces: `RULES.evaluate("itc.credit_note", on: date, reason: str, filing: str)` → `.value`:
  `{"reduce": "full" | "ca_check" | "none_yet", "prior_agreement_needed": bool, "check": list[str]}` and
  `.explanation`, `.citations`. `reason` ∈ `returned | discount | not_known | unclear`.
  `returned` → full; `discount` → full if not `prior_agreement_needed` else ca_check; `not_known`/`unclear` → none_yet.
  `check` always contains `"credit taken on the original bill"`, plus `"discount agreed before the sale"` when
  `prior_agreement_needed` and reason is discount.
- `@1` effective_from 2025-10-01, `prior_agreement_needed: true`. `@2` effective_from 2026-11-01, `false`.
  `selects_on`: the date the law's transition provision uses (supply or credit-note date), confirmed in Step 1.

- [ ] **Step 1: Verify citations** with WebSearch/WebFetch on e-Gazette (egazette.gov.in) or CBIC (cbic-gst.gov.in):
  the notification bringing the s.34(2) proviso into force on 1 Oct 2025, and the one bringing new s.15(3)(b) into
  force on 1 Nov 2026; also which date the transition uses. Leads to check, not facts: 16/2025-CT, S.O. 4206(E);
  03/2026-CT, S.O. 5791(E). Write in the card only what a primary page confirms; else
  "notification to be confirmed". Record what was found in the CHANGELOG entry.
- [ ] **Step 2: Write the two cards** with examples: returned→full; discount under @1→ca_check; discount under @2→full;
  not_known→none_yet; the @1/@2 boundary (2026-10-31 vs 2026-11-01).
- [ ] **Step 3: Run** `uv run pytest tests/test_rules.py -q` — Expected: FAIL (no logic function).
- [ ] **Step 4: Implement the logic function**; run again — Expected: PASS.

### Task 4: W4 credit-note case (backend)

**Files:**
- Modify: `src/gstagent/agent/cases.py` (new `credit_notes`; `from_matches` skips CRN records),
  `src/gstagent/agent/graph.py` (W4 nodes, options, decision checks, `ca_ims` reduction),
  `src/gstagent/agent/reply.py` (labels), `src/gstagent/agent/demo.py` (offline words, `cases_for`, `drive`),
  `src/gstagent/agent/demo_translations.json`, `src/gstagent/mock_gstn/app.py` (`itc_reduce`, IMS rows),
  `src/gstagent/dashboard.py` (`Decision.amounts`, IMS board link/lock, statuses), `src/gstagent/data.py`
  (workflow lists, `W4_REAL`), `src/gstagent/synth/practice.py` + two practice clients' data, the sample
  shop's GSTR-2B and register fixtures.
- Test: `tests/test_w4.py`; update fixtures whose counts move.

**Interfaces:**
- Consumes: Task 3's `itc.credit_note`; Task 2's `reduced` facts contract.
- Produces:
  - `cases.credit_notes(records: list[PortalRecord], books: list[BookEntry], period: str, shop: data.Shop,
    shop_lang: str) -> list[dict]`: one `{"case_id": "W4:<ctin|inum>", "workflow": "W4", "facts": {...}}` per CRN with
    `rev != "Y"`; facts: `period, ctin, supplier, invoice_no` (the note number), `invoice_date`, `taxable`, `tax`,
    `igst, cgst, sgst, cess` (strings), `in_register` (`"yes"|"no"`), `credit_taken_on_original: "unknown"`,
    `already_reversed: "unknown"`, `to` (owner), `lang`, `filing` (`monthly|quarterly` from the profile scheme).
  - `reply.ANSWERS` gains `discount`, `not_known` (with one line each in the prompt). W1 routing unchanged
    (unknown labels already hand to the CA).
  - Graph: `open_case` routes `W4 → w4_ask`; `w4_ask → approve → send → w4_wait → w4_understand → w4_route`;
    `w4_route`: `unclear` → `w4_ask` while `asks < MAX_ASKS` else `handoff_draft`; anything else → `handoff_draft`.
    W4's `handoff_draft` text: facts with sources, card outcome, "Check before deciding: …", the deadline, one
    recommendation (spec). Deadline: `gst.filing_calendar` GSTR-3B due date for the note's period (quarterly for
    QRMP); for Pending, the next period's due date.
  - CA options for W4: `accept_full`, `accept_part`, `accept_none`, `pending`, `reject` (the last two only if
    `ims.treatment` allows). `CA_IMS` maps the three accepts to `ACCEPTED`. `Decision.amounts: dict[str, str] = {}`.
    `ca_problem` refuses `accept_part` unless every head in `amounts` is a valid `Decimal` with ≤ 2 decimals,
    0 ≤ amount ≤ that head's GST, and a reason; `accept_none`, `pending`, `reject` need a reason.
  - `ca_ims` for W4 sends `{"action": "ACCEPTED", "itc_reduce": {h: str}}` (full: the note's heads; none: zeros) and
    on success sets `facts["reduced"]` and the outcome "The CA accepted it in IMS, reducing input credit by ₹X
    (SIMULATED)."; Pending: "The CA kept it Pending in IMS until <date> (SIMULATED)."
  - Mock `ImsAction.itc_reduce: dict[str, str] | None = None`; IMS rows gain `itc_reduce`; IMS board rows with a
    W4 case gain `case_id` and `locked: true` (no queue for them; `POST /api/ims` returns 409 for a locked key).
  - Status words (dashboard and frontend): `waiting_ca` = "Waiting for the CA", IMS action `PENDING` = "Pending in
    IMS", `NO_ACTION` = "No action: counts as accepted when GSTR-2B is made", accepted = "Accepted".
  - `data`: sample and practice scenario `workflows` gain `"W4"`; the real-client default gains `"W4"` only when
    `os.environ.get("W4_REAL") == "1"`.
  - Sample data: one new CRN not in the register, dated October 2026, a discount, from an existing supplier, with
    its 2B `cdnr` entry; `demo_translations.json` gets the W4 question in every demo language already recorded for W1
    (missing ones fall back to English with the existing note). Two practice clients get one CRN each via
    `synth/practice.py`.

- [ ] **Step 1: Write failing tests** in `tests/test_w4.py` (offline classify, mock portal):

```python
def test_credit_note_opens_w4_not_w1(): ...   # the new CRN gives W4:<key>, and no W1 case for it
def test_in_register_still_asks_the_reason(): ...  # HF/CN/07 waits for approval of a question to the owner
def test_returned_recommends_full_reduction(): ...  # hand-off text has "reduce input credit by ₹150"
def test_discount_before_nov_2026_needs_ca_check(): ...  # text has "agreed before the sale" and "From 1 Nov 2026"
def test_not_known_recommends_pending_with_deadline(): ...
def test_unknown_facts_are_listed_for_the_ca(): ...  # "Check before deciding" with "credit taken on the original bill"
def test_accept_full_sends_itc_reduce(): ...  # mock IMS row action ACCEPTED, itc_reduce == note heads
def test_accept_part_sends_typed_amounts(): ...
def test_w4_amounts_are_checked():
    for bad in ({"cgst": "-1"}, {"cgst": "999"}, {"cgst": "abc"}, {"cgst": "1.234"}):
        ...  # decide accept_part -> 422; mock IMS action still NO_ACTION
def test_ims_board_locks_w4_rows(): ...  # POST /api/ims for that key -> 409
def test_w4_off_for_real_clients_by_default(monkeypatch): ...
def test_w4_question_goes_in_owner_language(): ...  # hi-IN shop: draft lang hi-IN or English with the note
```

- [ ] **Step 2: Run** `uv run pytest tests/test_w4.py -q` — Expected: FAIL.
- [ ] **Step 3: Implement** the interfaces above.
- [ ] **Step 4: Run** `uv run pytest -q` into the scratchpad file and read the tail — update every count/fixture moved
  by the new sample CRN and the two practice credit notes, each to its right figure. Expected: all pass.

### Task 5: Frontend

**Files:**
- Create: `frontend/src/components/demo/StressTest.jsx`
- Modify: `frontend/src/components/demo/DemoControls.jsx`, `frontend/src/components/case/DecisionPanel.jsx`,
  `frontend/src/components/case/caseWords.js`, `frontend/src/components/case/CaseQueue.jsx` (W4 name),
  the IMS board component (`components/bills/ImsList.jsx` or `pages/client/Ims.jsx`, whichever renders buttons),
  `frontend/src/api.js` (two calls)
- Test: `frontend/src/stressLines.test.mjs` (`node --test`), for the pure helper that orders the five lines.

**Interfaces:**
- Consumes: Task 1 endpoints, Task 4 options/`amounts`/`locked`/`case_id`.
- Produces: `StressTest({ cid, onDone })` — buttons from `GET /api/demo/stress/{cid}`, after a press shows the five
  lines titled Tried, Failed, Caught by, Recovered, Recorded, then calls `onDone(case)`. Shown inside the demo box
  only when `demo` is true. Existing look: same button class as `DemoControls`, no new colours (Sprezza palette).
- W4 words: title "Credit note"; quick replies "Sent goods back", "Discount", "Don't know", "Let me check".
- DecisionPanel W4: "Accept, reduce by ₹X", "Accept, reduce by another amount" (one input per head with GST on the
  note, plus reason), "Accept, no reduction" (reason), Pending, Reject; no Accept or Reject is the suggested
  primary button.
- IMS board: a `locked` row shows its state words and "Open the case", no choice buttons.

- [ ] **Step 1: Write the failing node test** for `stressLines(result) -> [{title, text}]` (five, in order, skipping
  none). Run `cd frontend && npm test` — Expected: FAIL.
- [ ] **Step 2: Implement** the components; `npm test` — Expected: PASS; `npm run build` — Expected: built, no errors.

### Task 6: Field check sheet, docs, verification

**Files:**
- Create: `docs/field-check.md`
- Modify: `README.md` (W4 and the stress test in the feature list; proof section untouched until measured),
  `CHANGELOG.md` `[Unreleased]`, `PLAN.md` (owner, status, Progress log entry), `AGENTS.md` test count.

- [ ] **Step 1: Write `docs/field-check.md`** exactly as the spec's "CA field check" section: 12 cases (W1–W4) named,
  the six manual-first and six Vouchsafe-first fixed on the sheet, columns: case, order, right answer (agreed before),
  CA answer by hand, minutes by hand, CA answer with Vouchsafe, minutes with Vouchsafe, override (and why),
  unresolved; summary rows: accuracy each way, median minutes each way, overrides, unresolved; the fallback.
- [ ] **Step 2: Docs** — CHANGELOG, README, PLAN.md progress log (what changed, what is unverified: citations not
  confirmed, CA checks on 4(A)(5) netting and QRMP "one tax period").
- [ ] **Step 3: Verify** — `uv run pytest -q` (whole suite, read the tail), `cd frontend && npm test && npm run build`,
  then the offline dashboard in the browser pane: every stress button once on a case where it fits; a W4 case to each
  CA choice; and Return pack, GSTR-3B Table 4, IMS board, Today, Portfolio, Owner and Impact totals against Task 2's
  figures. Expected: all green, every total consistent across pages.
