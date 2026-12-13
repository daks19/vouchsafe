# Prove it live Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native, inline) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Live AI on the public fictional demo (with a daily budget and recorded fallback), a 3-minute short path, a cash-consequence line, a one-click tamper test and a visitor README.

**Architecture:** A new `live_ai.py` wraps the demo's offline reply reader and translator: scripted sentences and recorded translations stay recorded; anything else tries the live model inside a budget, and falls back on any error. `make_app` gets a narrow `live_ai` flag (not `real`). Frontend changes are small and local.

**Tech Stack:** Python 3.12 / FastAPI / pytest; React 19 / Vite; existing `llm.py` (Gemini, Groq backup).

**Spec:** docs/superpowers/specs/2026-12-13-prove-it-live-design.md

## Global Constraints

- Branch `dakshan/prove-it-live`. No `Co-Authored-By` or AI attribution in commits or PR text (AGENTS.md).
- The LLM never computes; `guard` stays on every live output. Public hosts: fictional data only; the existing `--live` refusal on public hosts stays.
- Money is `Decimal`. Plain, short user-facing text. No rival names anywhere in the repo.
- Without a key or without `LIVE_AI=1` the demo behaves exactly as today; the suite stays offline (mock every LLM call).
- Live budget: 200 calls a day for the whole demo, 25 per client workspace; each live call gives up after about 8 s.

## Review Focus

- Key missing/refused/rate-limited mid-click → recorded path answers, no 500 (Task 1 tests).
- Scripted sentence typed by a visitor → recorded reading, never the AI, never spends budget (Task 1).
- Budget spent → label says so, still answers (Task 1).
- A live translation that changes a figure → refused by the existing guard, English shown (existing `same_figures`; Task 2 asserts Ask still uses it).
- Cash line at zero held → hidden (Task 3).

---

### Task 1: `live_ai.py`: budget and wrappers

**Files:**
- Create: `src/gstagent/live_ai.py`
- Test: `tests/test_live_ai.py`

**Interfaces:**
- Produces:
  - `enabled() -> bool`: `LIVE_AI == "1"` and one of `GEMINI_API_KEY`/`GROQ_API_KEY` is set (calls `llm.load_dotenv()`).
  - `class Budget(daily: int = 200, per_client: int = 25)` with `take(client: object) -> bool` (False when either cap is spent; the daily count resets when the UTC date changes) and `left() -> int`.
  - `class Live(budget: Budget, client: object, offline_classify, offline_translate, live_classify=reply.classify, live_translate=language.translate)` with:
    - `classify(question: str, reply: str) -> str`
    - `translate(text: str, lang: str) -> str`
    - attribute `who: str`: what read/translated last: `"recorded rules"` or `"<llm.LAST>"` or `"recorded rules (AI limit reached)"` / `"recorded rules (AI busy)"`.

- [ ] **Step 1: Write the failing tests** (`tests/test_live_ai.py`): a Budget of `Budget(daily=3, per_client=2)`; `Live` built with fake `live_classify` that records calls and returns "arrived"; fake offline readers.
  - `test_scripted_reply_is_read_by_the_recorded_rules_and_spends_nothing`: `classify(q, demo.REPLIES["ta-IN"])` returns the offline answer, fake live not called, `budget.left() == 3`.
  - `test_other_text_goes_to_the_ai_and_the_label_names_it`: set `llm.LAST = "gemini test-model"`; `classify(q, "maal aa gaya bhai")` → "arrived"; `who == "gemini test-model"`.
  - `test_ai_error_falls_back_to_the_recorded_reading`: fake live raises `llm.Busy`; result is the offline one; `who == "recorded rules (AI busy)"`.
  - `test_no_key_falls_back_quietly`: fake live raises `llm.NoCredentials` → offline answer.
  - `test_client_cap_then_daily_cap`: 3rd call for one client returns offline and `who == "recorded rules (AI limit reached)"`; a second client can still take one, a fourth overall cannot.
  - `test_translation_prefers_a_recorded_one_then_ai_then_raises`: recorded text → recorded, live not called; unrecorded → live result; live raising `llm.Busy` → raises `llm.LLMError` (as `offline_translate` does).
  - `test_budget_resets_on_a_new_day`: monkeypatch the date function the module uses; after the day changes, `take` succeeds again.
  - `test_enabled_needs_flag_and_a_key` (monkeypatch env).
- [ ] **Step 2: Run** `uv run pytest tests/test_live_ai.py -q` → FAIL (module missing).
- [ ] **Step 3: Implement** `live_ai.py`. Offline path first for translate (`offline_translate` raising `LLMError` means "not recorded"); for classify, `demo.SCRIPTED` membership decides recorded. The 8 s limit: run the live call in `concurrent.futures.ThreadPoolExecutor(max_workers=1).submit(...).result(timeout=8)`; `TimeoutError` → treated as Busy. Catch `llm.LLMError` only; label busy vs limit as in the tests. Thread-safe counters (`threading.Lock`).
- [ ] **Step 4: Run** the tests → PASS.
- [ ] **Step 5: Commit** `git add src/gstagent/live_ai.py tests/test_live_ai.py && git commit -m "Live AI for the fictional demo: a daily budget, recorded fallback, and a label for who read it"`

### Task 2: Wire the flag, Ask and the case timeline

**Files:**
- Modify: `src/gstagent/dashboard.py` (`make_app` signature and the three AI assignments near line 269; `ask` route; `typed_reply` route; `main()` arg and the public-host guard); `src/gstagent/workspaces.py` (nothing if `functools.partial(make_app, ...)` carries the flag: add `live_ai` to both partials in `main()`).
- Modify: `frontend/src/components/shell/Ask.jsx` (the provenance line at ~165); `frontend/src/components/case/caseWords.js` (history line and source label for the new kind).
- Test: `tests/test_dashboard.py`

**Interfaces:**
- Consumes: `live_ai.Live`, `live_ai.Budget`, `live_ai.enabled()`.
- Produces: `make_app(..., live_ai: bool = False)`; `/api/ask` result gains `"answered_by": str`; a timeline note kind `"reply.read_by"` with summary `"Read by <who>"`.

- [ ] **Step 1: Write failing tests** in `tests/test_dashboard.py` using `make_app(lang="ta-IN", live_ai=True)` with `monkeypatch.setattr(live_ai, "enabled", lambda: True)` and monkeypatched `live_ai.Live` readers (or monkeypatch `reply.classify` / `language.translate` / `assistant.route` live call via `llm.ask_json`):
  - `test_ask_says_which_ai_answered_when_live_ai_is_on`: patch `llm.ask_json` to return `{"intent": "needs_me", "name": ""}` JSON; `llm.LAST = "gemini t"`; POST `/api/ask` "kitna kaam baki hai" → `answered_by` starts with `"gemini"`, `live` true.
  - `test_ask_falls_back_to_keywords_and_says_so_when_the_ai_errors`: `llm.ask_json` raises `llm.Busy`; answer present, `answered_by == "keyword match (AI busy)"`.
  - `test_typed_reply_is_read_by_the_ai_and_the_timeline_says_who`: drive a W1 case to the reply step (follow `test_stage_path_from_question_to_ca_decision`), patch `reply.classify` to return `"never_ordered"` and post a non-scripted text; the case timeline gains a `reply.read_by` event "Read by …".
  - `test_a_scripted_reply_is_never_sent_to_the_ai`: post `TAMIL`; `reply.classify` mock not called.
  - `test_live_ai_off_changes_nothing`: default app: `/api/ask` has `answered_by` `"keyword match"`.
  - `test_public_host_allows_live_ai_but_still_refuses_live` (call `main([...])` with `--host 0.0.0.0 --live-ai` expecting it to start is heavy: instead unit-test the guard by factoring `check_public(a, ap)`; see Step 3).
- [ ] **Step 2: Run** them → FAIL.
- [ ] **Step 3: Implement.** In `make_app`: `live_ai: bool = False`; when `live_ai and not real`: build `lv = live_ai_mod.Live(BUDGET, client_id, demo.offline_classify, demo.offline_translate)`, use `lv.classify`/`lv.translate` instead of the offline ones (before `_faulty`), keep `read_photo = replay_sample`. `BUDGET` is one module-level `Budget()` in `live_ai.py`. Ask route: `live = real or (live_ai and budget.take(("ask", client_id)))`; on `LLMError` → keywords with `answered_by="keyword match (AI busy)"`; success live → `"<llm.LAST> · the AI only picked the question; Vouchsafe wrote and checked the figures"`; not live → `"keyword match"` (or `"keyword match (AI limit reached)"` when the budget refused). In `typed_reply` after `run(...)`, when `lv` exists and `lv.who` was set by this call, `note(cid, "reply.read_by", f"Read by {lv.who}")` (use the lock-free `s["notes"]` append like `reply.typed` above it, inside the same `with lock`). `main()`: `--live-ai` store_true; `a.live_ai = a.live_ai or (os.environ.get("LIVE_AI") == "1" and live_ai_mod.enabled())`; the public-host guard keeps refusing `--live`; `live_ai` is allowed there only when not `--real` and not `data.SCENARIO["real"]` (ap.error otherwise). Pass `live_ai=a.live_ai` in both `functools.partial(make_app, ...)` calls. Frontend: Ask line shows `x.a.answered_by` when present (else the old text); `caseWords.js`: `case 'reply.read_by': return s;` and `SOURCE['reply.read_by'] = ['Reading', 'bg-violet-100 text-violet-900']`.
- [ ] **Step 4: Run** `uv run pytest tests/test_dashboard.py tests/test_live_ai.py -q` and `cd frontend && npm run build` → PASS.
- [ ] **Step 5: Commit** `git add src frontend tests && git commit -m "Demo: live AI for Ask, replies and translations, with who answered shown"`

### Task 3: The cash line

**Files:**
- Create: `src/gstagent/cash_line.py`
- Modify: `src/gstagent/dashboard.py` (add `"cash_line"` to the Return pack payload, the owner view payload and `/api/today`'s per-client block: find them with `grep -n "at_stake_parts" src/gstagent/*.py`); `frontend/src/pages/client/ReturnPack.jsx`, `frontend/src/pages/work/OwnerView.jsx`, `frontend/src/pages/work/Today.jsx` (one `<p>` each).
- Test: `tests/test_cash_line.py`

**Interfaces:**
- Produces: `cash_line(held_gst: Decimal) -> str | None`: `None` when `held_gst <= 0`, else `"₹{rupees} more to pay in cash this month while these bills wait, if your GST due is more than the credit you can use."`; the figure formatted by `rules.logic.rupees`.

- [ ] **Step 1: Tests**: `cash_line(Decimal("0")) is None`; `cash_line(Decimal("2820.50")) == "₹2,820.50 more to pay …"` (full string); the figure in the string passes `guard.check(text, [that figure])`; a payload test that the Return pack and Today responses carry the same text for the sample client.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** the function and the three payload fields from `money["at_stake_parts"]["held"]["gst"]`; render `<p className="text-sm text-gray-800">` when present (owner view: use the existing owner-card translation path if the page already translates a similar line, else show English and keep it out of the translated cards for now: note it in the CHANGELOG). **Step 4: Run** tests + build → PASS. **Step 5: Commit** `"Cash line: what held credit costs in cash this month"`.

### Task 4: Tamper test on the Audit page

**Files:**
- Modify: `frontend/src/pages/records/Audit.jsx`
- Create: `frontend/src/audit/tamper.js` and `frontend/src/audit/tamper.test.mjs`

**Interfaces:**
- Produces: `tamperedCopy(copy: {events: {summary: string, ...}[], fingerprint: string}) -> {copy, index: number}`: changes the first rupee figure (`₹` followed by digits/commas) found in an event's `summary` by +1 (else flips the last character of the first event's summary) and returns the event index changed.

- [ ] **Step 1: Test** (`node --test`, like the repo's other `*.test.mjs`): a copy with a `₹1,000` in event 2 → returned `index === 2`, summary now `₹1,001`, original object untouched; no ₹ anywhere → index 0 and the summary differs.
- [ ] **Step 2: Run** `cd frontend && npm test` → FAIL. **Step 3: Implement** `tamper.js`; in `Audit.jsx` add a button "Change one rupee in a copy and check it": gets the current copy (the same export object the page already builds for "Verify a copy"), posts `tamperedCopy(copy).copy` to `/api/audit/verify`, shows `Changed ₹… in event N: the copy stops agreeing at event M.`; and a second button "Check the untouched copy" showing "The copy agrees with its fingerprint." **Step 4:** `npm test && npm run build` → PASS; open `#audit` in the demo and press both. **Step 5: Commit** `"Audit: change one rupee in a copy and watch the check fail"`.

### Task 5: "See it in 3 minutes"

**Files:**
- Modify: `frontend/src/components/demo/DemoGuide.jsx` (a second step list `QUICK_STEPS` and a `mode` prop), `frontend/src/guide.js` if case picking needs the new steps' workflows, `frontend/src/components/landing/Landing.jsx` or the hero's button area (the landing already has an "Open the demo" button: add a second quiet link "See it in 3 minutes"), `frontend/src/App.jsx` (open the guide in judge mode when arriving with `#quick`).
- Test: `frontend/src/guide.test.mjs` if it exists (else a new small one).

**Interfaces:**
- Consumes: `STEPS` shape `{title, wf?, press?, say}`; `pickCases`.
- Produces: `QUICK_STEPS` (6 steps): 1 "The bill with no bill" (W1 case, Today), 2 "A wrong amount is blocked" (press "Try to break it" → the wrong-amount fault, wf W1), 3 "The question, in the shop's language" (press "Approve as owner (demo)"), 4 "The answer" (press "Never ordered"), 5 "To the CA, never an automatic reject" (press "Send to the CA (owner approves)"), 6 "The evidence line" (link to Audit). Text is plain and ≤ 30 words each.

- [ ] **Step 1: Test** (node): every `QUICK_STEPS` item has a title and say; every `press` label appears in `STEPS` or in a list of real button labels exported from the code that renders them (reuse the check the existing guide test makes, if any). **Step 2:** FAIL. **Step 3:** Implement; entering `#quick` signs in via the existing demo start (`/api/demo/start`) the way "Use the demo login" does, then opens Today with the guide in judge mode. **Step 4:** `npm test && npm run build`; in the browser: land on `/#quick`, step through all six pressing the real buttons. **Step 5: Commit** `"Landing: See it in 3 minutes, a six-step path through the agent's strongest case"`.

### Task 6: Reader README, docs, deploy note

**Files:** `README.md`, `docs/deploy.md`, `.env.example`, `CHANGELOG.md`, `PLAN.md`, `AGENTS.md` (test count).

- [ ] **Step 1:** README near the top: "For readers" with (a) a table of 8 to 12 claims, each with the test file::name that proves it (every named test must exist: check with `uv run pytest <id> --collect-only -q`); (b) real vs simulated (reuse `REAL_OR_NOT` wording); (c) known gaps in plain words. **Step 2:** `.env.example`: `LIVE_AI=1   # the public fictional demo: live AI for Ask, replies and translations (needs GEMINI_API_KEY; free tier: fictional data only)`; `docs/deploy.md`: the two Render values and the budget. **Step 3:** CHANGELOG `[Unreleased]` Added entries; PLAN.md progress entry; AGENTS.md test count. **Step 4:** run the collect-only check for every README test id → all found. **Step 5: Commit** `"Docs: a visitor section, the live AI settings, changelog and plan"`.

### Task 7: Whole-branch check and PR

- [ ] **Step 1:** `uv run pytest -q` (all green; report only failures) and `cd frontend && npm test && npm run build`.
- [ ] **Step 2:** Start `uv run python -m gstagent.dashboard --live-ai` locally with `LIVE_AI=1` and a key if one exists in the environment (else test the fallback path by leaving the key unset): check Ask, a non-scripted reply, `#quick`, the cash line, the tamper buttons in the browser; screenshot or text-read each.
- [ ] **Step 3:** Push `dakshan/prove-it-live`, open the PR to `main` (no attribution lines). Do not merge without the user's go-ahead.
