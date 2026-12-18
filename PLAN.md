# PLAN.md

Build plan for the prototype. Prototype due **13 Dec 2026**; final demo **27 Dec**.
Full detail lives in [docs/SPEC.md](docs/SPEC.md) §8. Update this file when a milestone moves.
Taking a task? Put your name in its Owner cell first, so two people (or two agents) never build the same thing.

## MVP: phases to a working product (final round)

The final round needs a working product that a real CA and shop use end to end, not a demo. Work goes phase by
phase, with no dates: a phase is done when every *Done when* box is ticked, checked in the browser, and merged. Each
session picks up the first unfinished phase (2 and 3 can run side by side once 1 is merged). The demo stays working
throughout, as **demo mode**. Shai keeps polishing the look on his own branch.

**Decided:** sign-in is email and password (hashed with the standard library's `scrypt`; phone OTP needs an Indian
SMS provider with DLT registration, so it's a roadmap item). Data is one SQLite file on saved storage. The GST portal
stays a manual step: the CA downloads GSTR-2B from the portal and uploads it, and does IMS actions on the portal from
our prepared list (no GSP access). Real data never goes through the free Gemini tier.

| # | Phase | Done when | Needs from Dakshan | Status | Owner |
|---|---|---|---|---|---|
| 1 | **Accounts** | A CA signs up and signs in; every page and API call needs a signed-in CA; a CA sees and changes only their own clients and cases (tested); users, clients and cases are saved in SQLite and survive a restart; real mode and demo mode are separate, and demo-only buttons (*A day passes*, *Approve as owner (demo)*, the guard demo, the demo guide) show only in demo mode; the public demo still opens straight into demo mode; a visitor who isn't signed in sees a landing page (what Vouchsafe does, *Sign in*, *Create account*, *Try the demo*) | — | Done 2 Dec (#39) | Dakshan |
| 2 | **Client setup** | A signed-in CA adds a client (trade name, GSTIN checked, language, period, who receives goods with their language); uploads that client's GSTR-2B JSON, purchase register (CSV) and bill photos from the screen; Vouchsafe matches them and opens the W1/W2/W3 cases; bad files get a plain error, never a crash; tested with the sample files | — | Done 2 Dec (#40) | Dakshan |
| 3 | **Real messaging** | Each person to ask (staff, owner, supplier) gets a Telegram link from the client page; tapping it links their chat; questions go to that chat in their language, and replies come back to the right case; the owner approves from the dashboard; nothing reaches a chat that wasn't linked; tested offline with recorded replies; `LLM_PROVIDER=lyzr` runs reply reading and translation on Lyzr (the hackathon's AI partner), still through the number guard, falling back if Lyzr is down | A Lyzr account and API key (for the Lyzr option) | Done 2 Dec (#41); Telegram checked live on a phone; Lyzr checked live 10 Dec | Dakshan |
| 4 | **Go live** | Runs on an always-on host with saved storage and a daily backup; live keys only in the host's settings; HTTPS; the real-data checks (paid AI key, consent) hold; sign-up limited to invited CAs; a restart loses nothing | Host account and payment; a paid AI key | Started: invite-only sign-up (`SIGNUP_CODES`), paid-key gate hardened, no free-tier fallback with real data (`shai/real-month`). Host, backup not started | |
| 5 | **Field run** | One real CA runs one real client through all of it (upload, questions to real staff, replies, CA decisions, read-back), following [docs/field-run.md](docs/field-run.md) and filling its two sheets; everything that broke is fixed; the slide numbers and the CA's price choice written up | The CA and the shop, with signed consent | Not started | |
| 6 | **Freeze and submit** | Build frozen on `main`; video recorded; deck updated with the field-run result; README says what is real and what is manual (GST portal) | Recording, submitting | Not started | |
| 6a | Review six compliance rules | Source-backed examples and cautious dashboard outputs | Independent CA validation | Merged 14 Dec (#133); cards keep `verify_before_release: true` until a CA validates them | Codex |

**Phases left: 3** (build: 4).

## Phases G1–G4: deeper cases, returns, team, landing (10 Dec 2026)

More depth on the work the CA already does in Vouchsafe, the returns and e-way pieces the problem statement names,
and a better first look. Every phase ends in a merged PR, a browser click-through and a CHANGELOG entry.

**Phases left: 1** (G4: speed score, app UI pass on a real phone). Owner column: put your name before you start.

| Phase | What | Done when | Size | Owner | Status |
|---|---|---|---|---|---|
| **G1** | **Trace this bill**: one page per invoice with photo → books row → GSTR-2B → question → reply (who, language, time) → CA decision → return pack line → audit event, each linked | Opening a W1, W2 and W3 case's trace shows every step that happened, in order, with its source; a missing step says "not yet" | Small–medium | Dakshan | Done 10 Dec (`dakshan/g1-trace`) |
| | **More bill checks**: quantity × rate, line totals against the bill total, amount in words, HSN against GST rate, duplicate bill, e-way bill needed (over ₹50,000) | Each check shows pass / fail / can't tell on the bill review; tested on the 40-photo synthetic set | Small | Dakshan | Done 10 Dec. A CA should confirm the 17-code HSN table; nil rates not checked |
| | **Credit held by age**: on Vendor chase, each supplier's held input credit in 0–30 / 31–60 / 61+ days; a bucket opens its bills | Buckets add up to the supplier's held total; clicking one lists exactly those bills | Small | Dakshan | Done 10 Dec (`dakshan/g1-trace`) |
| | **Installable app**: manifest, icon, service worker | "Install" works on Android Chrome and desktop Chrome/Brave; opens the demo full-screen | Small | Dakshan | Done 10 Dec: no installability errors in headless Chromium; not yet tried on a phone |
| | **Rest of the click-through findings**: Ask's at-stake table adds the portal-only line and a total (#3); E-way names its three checks, a result for each, "Try a sample trip" (#9); landing "Follow this invoice" under the phone (#10); samples tied to their own shop and a failed read keeps the filename and the failed check (#2); case history says which event caused each result (#8) | Each item reproduced first, fixed, and checked in the browser | Small each | Dakshan | Done 10 Dec (#3, #9, #10 in `dakshan/before-recording`; #2, #8 in `dakshan/g1-trace`) |
| **G2** | **GSTR-3B draft**: the form's numbered tables, Table 4 (ITC) from the return pack figures, each figure opening its bills, a downloadable summary; parts we don't have data for are labelled, not guessed | Table 4 totals equal the return pack; every other table says what data it needs; nothing is "filed" | Medium | Dakshan | Done 10 Dec (`dakshan/g2-returns`) |
| | **GSTR-1**: only once a sales register exists (none in the sample data); until then the page says so | — | Later | | The GSTR-3B draft names the sales register as what tables 3.1–3.2 and 6.1 need |
| | **Draft e-way bill from a bill**: prefilled from the bill, vehicle / PIN / HSN / distance checked with the `ewb.*` rule cards, validity worked out, a SIMULATED number and portal-format JSON | A bill over ₹50,000 gives a draft that passes the checks; a wrong vehicle number or PIN is caught; the number is marked SIMULATED. This covers the problem statement's "held consignments" | Medium | Dakshan | Done 10 Dec (`dakshan/g2-returns`) |
| **G3** | **Team and roles**: Settings → Team, invite an article assistant; roles CA / assistant / owner; only the CA approves outward actions | An assistant can work cases but their Approve is refused (tested); the audit trail names who did what | Medium | Dakshan | Done 10 Dec (`dakshan/g3-team`) |
| | **Bring your books**: upload the purchase register and GSTR-2B with a preview of accepted and skipped rows, the first error per file and the fix, before anything replaces the month | A bad period or a malformed row is explained and nothing changes until the CA confirms; a clean file opens cases | Medium | Dakshan | Done 10 Dec (`dakshan/g3-team`) |
| **G4** | **Landing redesign** with original motion: the phone's question becomes a case card, the card becomes the CA's decision, an audit stamp lands on it; GSAP ScrollTrigger + Lenis on the landing only, plainer motion inside the app; a static frame and reading order with reduced motion | Lighthouse performance ≥ 90 on mobile; reduced motion shows the static frame; the story reads with JavaScript off | Medium–large | Dakshan | New landing at `/` (12 Dec, swap PR). Reworked 13 Dec as one surface with a case desk (no scroll film, no GSAP or Lenis). **Left:** PageSpeed after deploy; the app pages review. |
| | **App UI pass**: tables, empty states, sidebar and Today | Each page checked at 1914 px and 375 px; no squeezed columns; contrast AA | Medium | Dakshan | Done headless 10 Dec; **left:** a real phone and Safari |

**Not building** (a full accounting suite: weeks of work, and not what Vouchsafe is for): sales and
purchase vouchers, receipts and payments, expenses, stock / batches / BOM / production, chart of accounts, journals,
day book, P&L, balance sheet, trial balance, receivables ageing.

## Milestones

| Due | Milestone | Done when | Status | Owner |
|---|---|---|---|---|
| 29 Nov | **P0 pipeline** | Bill photo → Claude fields → validators → matcher → CA-queue exception with reason and cited rule (synthetic data) | Done; fixtures are live Gemini recordings (27 Nov) | Dakshan |
| 3 Dec | **Agent + three workflows** | LangGraph loop runs W1, W2, W3 end to end on the mock portal, twice in a row, with approval pauses | Built, merged (PR #1); live run passed in Hindi, Tamil, Telugu (26 Nov) | Dakshan |
| 7 Dec | **Real channels** | Question and Sarvam voice reply in Hindi, Tamil, Telugu, Kannada, English and the other supported languages on a low-cost Android, through a Telegram bot (WhatsApp is locked, see Known gaps) | Tamil: all four W1 replies passed live and timed (30 Nov). Hindi: live LLM run passed, text only (30 Nov). Kannada: typed replies and synthetic voice passed live (10 Dec). A real person's Kannada voice and the other languages not run | Dakshan |
| 10 Dec | **CA dashboard + accuracy** | Dashboard shows each case with replies and proof; extraction accuracy measured on 20–40 real bills | Dashboard built and rehearsed live (28 Nov). Synthetic accuracy run: 40/40 bills, 600/600 fields. Real bills not started | Dakshan |
| 12 Dec | **Hardening** | Demo script rehearsed, video recorded, README says what is simulated and what was reused | `docs/DEMO.md` with extra moments; timed live rehearsal 30 Nov; public demo live (https://vouchsafe-demo.onrender.com); video not recorded | Dakshan |
| 13 Dec | **Prototype submitted** | | | Dakshan |

**Cut order if time runs short:** Q&A copilot → rule-change alert → notice check → Tally export. **Never cut W1.**

## Who does what, 29 Nov – 13 Dec

From 1 Dec Dakshan leads the build; Sachin's started tasks moved to him (see the Progress log for where each stands).

| When | Task | Owner | Status |
|---|---|---|---|
| 29 Nov | Live rehearsal of `docs/DEMO.md` with the phone: "never ordered" by voice, photo upload clicked through the page | Dakshan | Done 30 Nov: all steps passed (see Progress log) |
| 30 Nov – 2 Dec | Hindi and Kannada live runs; fix what breaks | Dakshan | Hindi text run passed 30 Nov; Kannada typed and synthetic voice passed 10 Dec; no real Kannada speaker yet |
| 3–6 Dec | Owner's read-back before filing ("what is being filed in your name", in their language, through `guard.check()`) | Dakshan | Built 29 Nov (dashboard card) |
| As bills arrive | Score real bills against the labels (`gstagent.accuracy` reading a labels file) | Dakshan | |
| From 29 Nov | Collect 20–40 real bills, each with **written consent**; label each in `docs/bill-labels-template.csv` | Dakshan | Consent form drafted (`docs/bill-consent-form.md`, 29 Nov); no bills yet |
| 30 Nov – 3 Dec | Certified copy of *Shaurya Alloys* (P&H HC, CWP-34296-2024): check paras 103(vi) and 103(iv) against `itc.evidence_pack@2`; then the 13 cards marked `verify_before_release` against CBIC text | Dakshan | Started 29 Nov: findings in `docs/legal-check.md`; judgment text still needed |
| 1–8 Dec | Deck: cost numbers, the ask, accuracy result; pick the persona (see Known gaps) | Dakshan | Draft deck built 30 Nov (13 slides, Claude artifact; link in the Progress log); placeholders: problem numbers, the ask, real-bill accuracy |
| Anytime | Native speakers to check the Hindi, Kannada and Tamil messages | Dakshan | Started 29 Nov: sheet in `docs/native-check.md`; live translations in `docs/native-check-texts.md` (30 Nov) |
| 13 Dec | Credit notes (W4), the credit-note sign fix and the demo's "Try to break it" panel (`docs/superpowers/specs/2026-12-12-credit-notes-and-break-it-design.md`) | Dakshan | Merged |
| By the final | CA field check: one CA, 12 cases, by hand and with Vouchsafe (`docs/field-check.md`) | Dakshan | Sheet ready; not run |
| By 13 Dec | CA field comparison: send the CA and shop asks, run 12 real no-bill cases (`docs/real-cases.md`), one results page + slide | Dakshan | Asks drafted; consent Part 2 ready; loader built. Not sent |
| Before the deck | Decide the price: AI + voice cost ≈ ₹13 per shop a month vs ₹20 per client at ₹499/25 | Dakshan | Open |
| Before 9 Dec | Phone session: café path live on Telegram (timed), pull the Wi-Fi mid-run, print the W3 evidence pack once | Dakshan | Open (the pack was checked as a PDF 10 Dec, not on paper) |
| Anytime | W2 amount mismatch: books vs portal side by side, the differing cells highlighted | Dakshan | Done 1 Dec (#35) |
| Anytime | Why 2 of 6 Telegram sends took ~50 s (text first, then the voice upload); needs the bot keys and the demo chat | *open* | Not started |
| 13 Dec | Auth page: Supabase accounts, a demo login, the demo opens after it | Dakshan | Merged |
| 13 Dec | Twelve features, phase 1: cases in money order, supplier filing record, hidden-instruction test, Evidence page, three-year limit and GSTR-3B lock (`docs/superpowers/plans/2026-12-13-twelve-features.md`) | Dakshan | Merged 13–14 Dec (#129, #130) |
| 13 Dec | Twelve features, phase 2: owner morning note, rent reverse charge, 17(5) check, notice reader | Dakshan | Merged 13–14 Dec (#129, #130) |
| 13 Dec | Twelve features, phase 3: bulk GSTIN check, IMS undo, MSME pay-by list | Dakshan | Merged 13–14 Dec (#129, #130) |
| 9–10 Dec | Full rehearsals; a helper holds the phone as Manju (or Dakshan plays both) | Dakshan | |
| 11–12 Dec | Record the video | Dakshan | |
| 13 Dec | Submit | Dakshan | |

**Real bills:** never in the repo (it is public) and never through the free Gemini tier (Google may train on it).
Photos and filled-in labels go in `data/real_bills/` (git-ignored); only the final score is committed. Reading them
with the AI needs a paid key or each owner's OK for that.

## P0: left to finish (by 29 Nov)

- [x] Run the live LLM call once with a key (`cp .env.example .env`, Gemini's key is free):
      `uv run python -m gstagent.ca_queue <png> --save-reply out.json`.
      Compare it with the hand-made fixture, then replace the three `.reply.json` files with real recordings.
- [x] The three `.reply.json` fixtures are live Gemini recordings (27 Nov); README says P0 is done.

## Next: agent + three workflows (by 3 Dec)

New code in `src/gstagent/agent/` (LangGraph, SQLite checkpointer, `interrupt()` before every outward action).

- [x] Cases: one per mismatch (`agent/cases.py`), each a LangGraph thread saved in SQLite. Not yet `models.Case`.
- [x] **W1 Confirm the delivery:** a 2B line with no bill → ask the receiver (text first; voice comes on 7 Dec).
      Three answers: arrived (ask for the bill) / still coming (recommend IMS Pending) / never ordered (CA exception).
- [x] **W2 Supplier correction:** owner approves → message the supplier → wait for the GSTR-1A event in
      `mock_gstn` → re-match → close, or escalate to the CA with the 16(4) date.
- [x] **W3 Keep purchase evidence:** add a "cancellation backdated" event to `mock_gstn`, plus supplier snapshots
      (`snapshots.py`) → list exposed invoices → evidence pack (`itc.evidence_pack`), with proof present and missing.
- [x] Append-only audit log per case (`case.open`, `owner.approved`, `shop.asked`, `supplier.messaged`,
      `ims.pending_saved`, `ca.handoff`, `case.closed`). The CA's decision is `ca.decided` (28 Nov).
- [x] Agent-loop tests on the mock portal: each workflow twice in a row, with approvals replayed (`tests/test_agent.py`).
- [x] Review and merge `dakshan/agent-loop` into `main` by pull request (PR #1).
- [x] Multilingual: messages go out in each recipient's language (shop: profile; supplier: own record), with the
      English beside it for the owner; replies understood in any Indian language. 11 languages in `language.py`.
- [ ] Run the demo with `--live` in several languages (e.g. `--lang hi-IN`, `ta-IN`, `te-IN`) so the LLM really
      translates and reads replies; have native speakers check the messages and the demo replies (needs a key).
- [x] Group a supplier's open W2 cases into one message (10 Dec).

## Later milestones, in short

- **7 Dec:** `channels/telegram.py` (bot: text, voice note, answer buttons; no tunnel needed) and
  `channels/voice.py` (Sarvam speech-to-text and text-to-speech). `channels/whatsapp.py` stays for production.
- **10 Dec:** CA dashboard from the IPO SHERPA UI kit (client list, exception queue, readiness meter, audit trail,
  hash-bound approval); phone-sized `Shop.jsx` fallback; owner's "what is being filed in your name" read-back in
  their language, through `guard.check()`; accuracy run on consented real bills. Tally XML export if time allows
  (educational mode: vouchers dated 1st, 2nd or 31st only).
- **12 Dec:** clean-up pass (no SEBI/DRHP/ICDR/banker wording), README credits line from spec §13, demo video.

## Known gaps and open questions

- **WhatsApp is locked.** Meta flagged the new account `BUSINESS_VERIFICATION_NEEDED` (27 Nov); every send fails
  with 131031. Verifying needs a registered business's documents (GST certificate, incorporation, bank statement)
  and 2–10 days. The live demo uses a Telegram bot instead; on stage: "the channel is a plug-in, production runs on
  a verified WhatsApp number". `channels/whatsapp.py` is kept. Twilio's WhatsApp sandbox was the other option
  (100 free messages, rejoin every 3 days, Twilio's sender name).
- Image duplicate check is an exact-bytes hash; switch to a perceptual hash once real photos come in.
- Arithmetic check assumes one GST rate per bill.
- CA-queue API keeps its state in memory.
- Demo persona: decided 30 Nov. Ramesh owns Sri Lakshmi Agro Traders (farm supplies and hardware, Mysuru), so the
  deck matches the synthetic data; no code change. Say "farm supplies and hardware", not "hardware trader".
- Groq reads bills worse than Gemini (1 of 3 fully right on 27 Nov); it is only the backup. `claude` (paid) is
  untested live.
- Lyzr works for text (10 Dec; about 0.72 credits for all the testing); credit terms unknown. LangGraph stays.
- Cards marked `verify_before_release: true` need checking against primary text (CBIC/GSTN) before 27 Dec.
- 2 of 6 live Telegram sends took ~50 s (the others 7–11 s); Sarvam speech is 3–4 s, so it is Telegram. Cause unknown.
- The W3 evidence pack was checked as a PDF (10 Dec), not on paper, and not after a CA decision.
- No dark appearance. Not tried on Safari, Firefox, a screen reader or (since the redesign) a real phone.
- The demo's recorded translations still use the wording from before the 10 Dec AI tuning.
- On reload a few pages ask for data once without the client in the address (404), then correctly.
- A delivery question names the owner as approver, but with team roles only the CA can approve.
- Gemini's free tier rate-limits after about 15 quick calls.
- A visitor's first load on the public demo can take 20–30 s right after a deploy.
- The public demo (Render free tier) sleeps after ~15 minutes idle; the first visit then takes up to a minute.

## Progress log

Newest first. One entry per work session, by whoever did the work (person or agent): what changed, where it was
left, and what the next person should do first. Keep each entry to a few lines; details go in CHANGELOG.md.

**19 Dec (Codex).** Added a landing shortcut to the AI safeguards and raised the test panel to the current case action in the walkthrough. Kept Tally visible while its bill count loads.

**19 Dec (Codex).** Consolidated the active demo in `gst-agent-landing` on port 8000, including the Tally export and upstream runtime fixes. Older local worktrees are filed under `archive/vouchsafe`.

**19 Dec (Codex).** Made walkthrough safeguard scenarios and their results easier to read without changing how the simulations run.

**19 Dec (Codex).** Opened all workspace routes, reconciled the primary jury figures for both sample clients, and added source notes and audit limits to `docs/DEMO.md`.

**19 Dec (Codex).** Replaced the filing navigation row with persistent page and case tabs. Sidebar selections open or activate a tab, and client-scoped tabs return to their saved client.

**18 Dec (Codex).** Connected the filing screens for the jury run. Today surfaces the top decision, cases link to their invoice comparison, and the draft's ITC source opens the relevant bills in the return pack.

**18 Dec (Codex).** Moved proof and both walkthrough entry points to the landing page and kept rehearsal controls in the walkthroughs. Normal Cases keeps its workflow actions and a brief simulation notice.

**18 Dec (Codex).** Fixed case switching so the pane stays in sync with the selected invoice and opens at the top.
Verified row switching on local ports 8000 and 8001 and open-tab switching on 8001.

**14 Dec (Dakshan, agent): wrap-up.** All twelve features, live AI, the rule-card fixes (PR 133), voice typing that records and
transcribes where the browser has no speech service (PR 131) and the secret-file fix (PR 132) are on `main`. The demo redeploys
from `main`. Unverified: Sarvam with Brave's audio format beyond one try; the Lyzr path beyond one text call; the seven rule
cards stay `verify_before_release: true` and no CA has validated them. The owner lines were read by one person fluent in three of
the ten languages. Next: nothing required; minor leftovers are in the review notes.

**13 Dec (Codex) · Six compliance rule corrections.** Local branch `dakshan/rule-review-fixes` from
`79ba09b`. Updated cards, API, register import, notices, rent, bill checks and deadlines. Original cards
archived unchanged. Two fictional confirmations demonstrate the payment screen. All 49 Python test modules
ran in four groups (888 passed, one missing-fixture skip which passed separately using the recorded
40-photo dataset). Used temporary event-loop polling for offline tests because the sandbox blocks
socket wakeups. Frontend build and 13 frontend tests passed. Rendered deadlines, rent, GSTR-3B and the
conflicting notice offline. Live portal, browser deployment and independent CA validation remain open.
Keep verification flags on. Check upstream before merging as GitHub DNS was unavailable.

**13 Dec (Dakshan, agent): twelve features, phase 3.** Branch `dakshan/depth` (from `dakshan/owner-and-law`).
Built: check-all supplier GSTINs; IMS undo with audit events; the MSME pay-by list (`msme.payment_due`). All twelve
features are now built across three local branches, none pushed. Cards awaiting a CA's check: `gst.time_bar`,
`gst.gstr3b_lock`, `gst.rcm_rent`, `itc.blocked_17_5`, `notice.reply_time`, `msme.payment_due`. Unverified: native
speakers for the five new owner lines; the notice reader on a real notice. Next: push and open the PRs when Dakshan says.

**13 Dec (Dakshan, agent): twelve features, phase 2.** Branch `dakshan/owner-and-law` (from `dakshan/quick-wins`).
Built: the owner's morning note and its send (recorded in 10 languages, audit chain now includes non-case events);
`gst.rcm_rent` with the self-invoice draft; `itc.blocked_17_5` and a staff-lunch sample bill; the notice reader
(`notice.reply_time`, a simulated DRC-01C). Unverified: the five new owner lines need a native speaker; four new cards
need a CA's check; the notice reader has only been run on the recorded sample, never on a real notice. Not pushed.
Next: phase 3 (`dakshan/depth`).

**13 Dec (Dakshan, agent): twelve features, phase 1.** Branch `dakshan/quick-wins` (plan:
`docs/superpowers/plans/2026-12-13-twelve-features.md`). Built: cases in money order with the reason; the supplier page's
filing record and hold advice; the hidden-instruction stress test; the Evidence page; `gst.time_bar` and
`gst.gstr3b_lock` with the Deadlines list and the GSTR-3B note. Unverified: both new cards need a CA's check against the
GSTN advisories. Not pushed. Next: phase 2 (`dakshan/owner-and-law`), then phase 3 (`dakshan/depth`).

**13 Dec (Dakshan, agent): live AI, a short guided path, a cash line and a tamper check.** Branch
`dakshan/prove-it-live` (spec and plan in `docs/superpowers/`). `live_ai.py` wraps the demo's reply reader and
translator: scripted replies and recorded translations stay recorded, anything else may use the AI inside a daily
budget and falls back with a label. `--live-ai` or `LIVE_AI=1` switches it on; without a key nothing changes. Also
the `#quick` path, the Return pack's cash line, Audit's "change one rupee" check and the README's claim table.
Unverified: a real call to the free tier (no key was available here; the fallback path was clicked through); the cash
line in the owner's own-language cards and on Today. Next: add `LIVE_AI=1` and `GEMINI_API_KEY` on Render, then try
Ask and a typed reply on the live site.

**13 Dec (Dakshan, agent): credit notes and "Try to break it".** Branch `dakshan/credit-notes`. A supplier's credit
note is now its own case (W4): the owner says what it was for, the `itc.credit_note` card (v1 to 31 Oct 2026, v2 from
1 Nov) and the CA decide, and the CA's Accept carries the credit to reduce per tax head (full, typed, or none). Credit
notes no longer add to Ready to claim: the sample's is ₹1,61,820.50 on 30 bills (was ₹1,61,970.50 on 31), and every
page that shows it moved with it. The demo's "Try to break it" panel makes one fault happen on a case and shows what
caught it. Translations for the new texts are recorded. Not verified: the notifications were read from copies, not the
gazette; a CA should confirm the GSTR-3B 4(A)(5) netting and the QRMP "one tax period" Pending limit; the field check
(`docs/field-check.md`) has not been run, so nothing about it may be claimed. W4 is off for real clients unless
`W4_REAL=1`. Next: final review, then a PR.

**13 Dec (Dakshan, agent): credit-note counts** (`dakshan/w4-consistency`). From an outside click-through of the live demo: the W4 owner reply was missing from Conversations, Impact and Today, Impact's breakdown left W4 out, Today called a W4 case "Review supplier message", and the landing's language switch changed the invoice without saying why. All fixed; 4 tests; checked in the demo by driving a W4 case to the owner's answer. Not done: one invoice in every language (only CP/7781 has all ten recorded). Next: a live AI run with fictional data, a CA's sign-off and time measured, who pays.

**13 Dec (Dakshan, agent): fresh site for returning visitors** (`dakshan/fresh-site`). Found on the live demo after the five Supabase values went in on Render: Chrome kept showing the old landing. Cause: no cache headers on the page and `sw.js`. Fixed on the server and in the worker; one test. Checked: the suite; not checked: the live site after this deploys. Next: Create account on the live demo (needs a typed password), a real phone, the field run.

**13 Dec (Dakshan, agent): calmer pages** (`dakshan/calm-pages`, on top of the review fixes). Bill review, Settings, Impact, Conversations, Portfolio and E-way lose their cramped side-by-side layouts. Checked headless in the demo: each page loads, no sideways scroll. Not checked: a real phone, Safari. Next: a real-phone pass, then the field run.

**13 Dec (Dakshan, agent): review fixes.** The 8 findings from the app review (Today, Cases, a case page) are fixed on `dakshan/review-fixes`. Not checked: the new input focus ring in a focused browser, the filter-row fade on a real phone. Still crowded: Bill inbox, Settings, E-way, Impact, Conversations, Portfolio. Next: those pages, then a real-phone pass.

**13 Dec (Dakshan, agent): landing desk.** The landing is one surface of about 2,000 px (was 9,764): a hero with the
case's question and one "Open the demo" button, and beside it a desk that plays the case's five steps in place (every
4.5 s, paused by hover, focus, a hidden tab or a click; a pause button; the answer step takes the shop's answer and the
language). Then the figures in a row, a tagline whose words light up, five FAQ answers, the footer. The scroll film,
"Try it", Lenis, GSAP and the placeholder clip are gone; all motion is short CSS transitions (150/250 ms). Checked in
the browser at 320, 390, 1024 and 1440 px and with a Tamil message; not checked: reduced motion in a real browser,
Lighthouse. Later the same day: the demo login signs in at once, Sign out shows in the demo, Today is one column, Ask has voice typing and a quiet language line, and a bell counts unseen replies. Not checked: the real microphone, a real phone, Safari. Next: Bill inbox, Settings and E-way have the same crowded layout; then the 8 review findings (Ask button covering content first).

**13 Dec (Dakshan, agent): auth page.** Passwords go to Supabase Auth from the server (`supa.py`) when its three values
are set; the demo has a shared demo login that opens each browser's own practice copy, and Create account there makes
the account only. Checked live: the demo user exists in the `vouchsafe` project (Tokyo region) and signs in. Not done:
Render's environment values, Google sign-in, password reset, the landing rework (waiting for references).
Next: open the PR, add the five values on Render, then the landing rework.

**12 Dec (Dakshan, agent): landing film.** The scroll-played film is built (`landing/FilmStage.jsx`, `filmTimeline.js`,
`phases.js`, `TryIt.jsx`); the old Film, filmScrub and chapters are gone. Checked at 1440 px for all three bills; tests
green. Not checked: the phone layout, CLS at 390 px, a long Tamil or Telugu message at 1024 px.
Later the same day: the app's header (round logo, a calendar of every filing date in place of the period, search on
the right), the client picker in the side menu, larger type with serif headings, and calmer pages (no all-caps
labels, plain number tiles, a decluttered case). A cron-job.org job opens the demo every 5 minutes so Render does
not sleep. Checked at 1600 px; the 375 px phone pass is still to do.
After the merge: on Render a new visitor's first `/api/today` (every client's month) takes about 100 s and holds up
other calls, so the calendar now asks for it only when opened. The Today page still pays it on a first visit.

### 2026-12-12 (the landing swap, phase 3 of the redesign) · Dakshan
- Branch `dakshan/landing-swap`: `Tour` is the page at `/`; the old landing's code and its scroll-story CSS are gone,
  and its proof figures moved to the end of `Tour`. `index.html` draws the new header, phone bar and hero before any
  script, and its no-JavaScript story follows the three bills through the nine steps. Tests in `tests/test_landing.py`
  keep both in step with `Tour.jsx` and keep the keep-list equal to the step ids.
- Fixed on the way: the bills section showed one button until the other two arrived, and bills arriving before the
  sample showed the wrong case first; both moved the page. The proof section and footer now wait for the data, and the
  page always reserves its scrollbar.
- Measured here (local, built): layout shift 0 at 375 and at 1440 px; largest paint is the heading (H1#hero-h) at 72 to
  96 ms local. Contrast: 0 pairs under 4.5. Not checked: a real phone, PageSpeed (until it deploys), ESLint (the repo
  has no ESLint config).
- **Next:** PageSpeed on the live demo (Task 6 of the plan), then phase 4: real phone and Safari, native-speaker pass,
  Lighthouse, `docs/LANDING_QA.md`.

### 2026-12-12 (landing steps 6 to 9, phase 3 of the redesign) · Dakshan
- Branch `dakshan/landing-end`: Answer, Decide, Prepare and File in `components/landing/Steps.jsx`. `practice.later`
  drives each bill's case to its end in a throwaway copy (the shop's scripted answer, the CA's demo choice) and keeps
  what the CA was offered, the timeline, and the client's GSTR-3B Table 4(A)(5) figure with what is kept out of it.
- A test checks every bill's figure equals what "Open the full return pack" shows in the visitor's own copy, and that
  Reject is among the CA's choices only where the IMS record allows it.
- File links to this exact case in the CA's day. Fixed: "You's turn" now reads "Your turn"; the hero stamp's landing
  animation no longer widens the page on a phone for a moment.
- Checked here: all three bills, desktop and 375 px; the case link opens the case; contrast passes.
- **Next:** the swap PR: the new landing at `/`, its first paint in `index.html`, then a PageSpeed check.

### 2026-12-12 (landing steps 1 to 5, phase 2 of the redesign) · Dakshan
- Branch `dakshan/landing-steps`: `components/landing/Steps.jsx` (Read, Check, Draft, Guard, Approve) at `/?landing=new`.
  All of it comes from the case itself (`practice.card`): the draft awaiting approval and its hash, the real number
  guard on a changed amount, the rule cards with a citation each, the dates. Read shows the books beside GSTR-2B (or
  the registration record) plus one sample bill photo with the AI's recorded reading.
- Decided with Dakshan: keep the three case kinds; Read shows the records, not a photo of these bills (none exists),
  and no unclear field is faked (no recording has one).
- Checked here, all three bills: short tap does not approve, a 0.6 s hold (or held Enter) does; the guard blocks the
  changed figure; the shop's message in 7 scripts, the supplier's in Odia and English. 375 px fits; contrast passes.
- **Not checked:** a real phone's long-press and vibration; reduced motion in a browser set to it (the code skips the
  animations).
- **Next:** phase 3, steps 6 to 9 (answer, decide, prepare, file) for all three bills, then swap it in at `/`.

### 2026-12-12 (landing rail, phase 1 of the redesign) · Dakshan
- Branch `dakshan/landing-rail`: the new landing at `/?landing=new` (`components/landing/Tour.jsx`, its own download).
  Hero with three bills, one per kind of case (W1 from the language's sample, W2 and W3 from `/api/demo/bills`); the
  turn rail (steps list on a wide screen, the four holders and a step picker on a phone); nine steps, each saying
  what happens to the chosen bill. On the shop's bill, Draft, Answer and Decide already show today's phone and case.
- Checked here at 1440 and 390 px: the rail follows the scroll, arrow keys and Home/End move along it, a step link
  opened fresh lands on its step, Back returns, contrast passes; `/` is unchanged and doesn't download the new one.
- **Not done yet:** first paint and the PageSpeed check for the new landing happen when it replaces `/` (after phase 3).
- **Next:** phase 2, the hands-on parts of steps 1 to 5 (read, check, draft, guard, hold-to-approve) for all three bills.

### 2026-12-12 (palette) · Dakshan
- Branch `dakshan/palette`: the app's colours change in one place, the Tailwind scales in `frontend/src/index.css`
  (paper #F9F7F2, ink #0C2B22, muted #3C554E, accent #376769, tint #E0EAE9, stamp #A8321C, haldi #E3A21A for fills,
  haldi text #7A5200). Other hues in the code (emerald, sky, blue, indigo, violet) now point at these. Landing and
  e-way colours written by hand moved to the scales; the app icons and the theme colour are the new teal.
- Checked: every text and background pair the code uses is 4.5:1 or better (the faint ones are decorative or icons at
  3:1 or better); screenshots of the landing and every page before and after, phone views, and the printed return pack.
- **Next:** the landing redesign, which builds on these colours.
### 2026-12-12 (heading font) · Dakshan
- After #111 went live, PageSpeed mobile **84**, largest paint still 4.5 s: the heading drawn from `index.html` paints in the
  fallback font, Fraunces arrives from Google, then React's copy (now in the wider font) counts as a new, larger paint.
  Reproduced on a test page (the second heading was reported, 34,304 against 27,702).
- Branch `dakshan/heading-font`: Fraunces bold (Latin and Latin-extended, about 67 KB, with its licence) served from
  `frontend/public/fonts/`, declared and preloaded in `index.html`; Google now serves only the medium weight.
- Checked here: the bold font is in by 23 ms, before the first paint; one largest paint (the heading); no layout shift;
  ₹ draws in Fraunces. **Not measured:** PageSpeed on the live site: run it after the merge.
### 2026-12-12 (submission prep) · Dakshan
- Branch `dakshan/readme-real`: README status brought up to 12 Dec, and a "real, simulated or done by hand" section
  (the CA downloads GSTR-2B, acts in IMS from our list, and files; messages in real use only to linked chats).
- Deck (private Claude artifact, link in the 30 Nov entry) updated: rule counts, real vs simulated vs by hand, and the
  real-bill accuracy card now says "Next" (no real bills scored yet).
- Still open on the deck, for the team: the problem slide's two numbers (with sources), the ask, the price.
- `dakshan/heading-font` (#112) is open: merge it, then PageSpeed mobile can be re-run.

### 2026-12-12 (landing first paint) · Dakshan
- After #110 went live, PageSpeed: **desktop 96, mobile 83** (layout shift 0, largest paint 4.7 s: the heading waited for
  the script). The first mobile run right after the deploy scored 65: the sample invoice failed to load (the landing's
  questions were being built twice at once on the small host) and the page jumped.
- Branch `dakshan/landing-first-paint`: `index.html` draws the landing's top before any script; the questions are built
  once and a visitor during the build waits for it; the page asks again once if it fails.
- Checked here at 375 and 1280 px: largest paint = first paint (the heading, about 0.3 s), no layout shift, `#today` opens
  without the landing flashing, a real install (`--real`) gets the page without it. 675 tests and 7 frontend tests pass.
- **Not measured:** the PageSpeed score on the live site: run it after the merge. Not tried: JavaScript off in a browser.

### 2026-12-12 (landing speed) · Dakshan
- Branch `dakshan/landing-speed`. PageSpeed on the live demo, 12 Dec: **desktop 93, mobile 59** (largest paint 4.8 s, layout
  shift 0.316, fonts blocking 0.75 s); accessibility 100, best practices 96, SEO 100.
- Fixes: the landing draws after `/api/mode` instead of after the whole practice is made; its language bar and card hold
  their size; fonts load without blocking; the cases workspace loads on its own (main script 439 to 371 kB).
- Checked here: no layout shift with the sample data delayed 2 s at 390 and 1280 px; every page opens; 673 tests pass.
  **Not measured:** the mobile score itself (PageSpeed only runs on the live site): run it again after the merge.
- The first visit after the host sleeps takes about 18 s (free host). Every landing visit still makes a practice copy.
- Next: merge, re-run PageSpeed on mobile; if it is still under 90, the next step is a heading painted from `index.html`.

### 2026-12-11 (dashboard cleanup) · Dakshan
- On `dakshan/scroll-story`: queue pages cut to one task per row, phone cards, page-load recovery, landing repeats
  removed (invoice alone in the hero, language picker, short before/after for the number check).
- Checked in the browser at 1440 and 390 px; no sideways scroll on the 20 app pages.
- Unverified: Tamil and other owner-view copy by a speaker, Safari/Firefox, printing, real mode.
- Next: review the PR, click through the offline dashboard, then merge.

### 2026-12-11 (scroll story) · Dakshan
- #106, #107 and #108 merged to main (admin bypass); live demo checked on desktop and at phone size.
- Branch `dakshan/scroll-story`: the landing's "One invoice, three places" now pins and follows the scroll (one
  progress value drives the slip, the panels and the text; the old step fades out before the new one fades in).
- Unverified: reduced motion on the landing (by code only), Safari and Firefox, touchpads with momentum scrolling.
- Next: push and open a PR to main.

### 2026-12-11 (GST pictures) · Dakshan
- Branch `dakshan/gst-pictures`, on top of `dakshan/ui-upgrade` (#107). Merged as #108. Plan:
  `docs/superpowers/plans/2026-12-11-gst-pictures.md`.
- Three pictures, always shown, no setting: a flow chart (Recharts Sankey) on Return pack, GSTR-3B Table 4 in plain
  words, and a labelled 45-day deadline strip on Deadlines and Today. Both a plain and a chart version of each were
  built and compared; each page kept the one that reads best (decided 11 Dec).
- Unverified: a real printer (PDF print checked); reduced motion on the flow chart (by code only); a client with
  only "ready" bills (no sample client has that; covered by tests). The flow chart reads the window width once, so
  rotating a phone keeps the old margins until the page reopens.

### 2026-12-11 (night, UI pass) · Dakshan
- Branch `dakshan/ui-upgrade`, on top of `dakshan/landing-page` (#106): **merge #106 first**, then this one.
- Frontend files now follow the menu (`pages/work|client|tools|records`, `components/shell|case|landing|clients|bills|demo|ui`);
  `pages/data.jsx` is gone. Each client page opens with a summary band (one sentence, key figures, how the rows
  split); Today opens with the morning in one line; Conversations show as threads; an empty Bill inbox explains the
  four steps; a drafted e-way bill prints as a paper slip; on a phone Today's first decision is above the fold; menu
  pages load on first open. Server: `/api/suppliers` gains `totals`, conversation messages carry `lang`.
- 669 tests, 4 frontend tests and the build pass; every page clicked through at 1440 and 390 px with no console errors.
- Unverified: screen reader; the bands on a client with no data at all in real mode; Lighthouse after the split.
- Next: review and merge #106, then this PR; click through the public demo.

### 2026-12-10 (hand-off) · Dakshan
- Brought README, DEMO and this plan up to date with today's work. 668 tests, 4 frontend tests and the build pass.
- **All of 10 Dec's work is still uncommitted** on `dakshan/landing-page` (from `df30ea5`); the public demo does not
  have it.
- Next: commit, pull request, merge, click through the public demo. Then the CA and shop asks, native speakers, a
  real-phone session, and the submission by 13 Dec.

### 2026-12-10 (keyboard and print) · Dakshan
- Tabbed through landing, Today, a case and the owner view with real key presses; printed a cancelled-registration
  pack to PDF. Fixed the pack's false "not applicable" lines, the unreachable reply buttons, and added a skip button.
- Unverified: a screen reader; the data pages by keyboard; a pack printed after the CA's decision; a real printer.
- Next: commit and open a pull request (waiting for the owner's yes).

### 2026-12-10 (owner view) · Dakshan
- Restyled `OwnerView.jsx`; added a visible "Sent / Not sent" stamp (reuses the recorded labels, no new strings).
- Tried Send in Telugu and Don't send in Kannada, with one and two drafts, at 390 and 1366 wide. Not tried: the
  read-back card after the CA prepares it, "Listen" (needs live voice).
- Next: commit and open a pull request (waiting for the owner's yes), then keyboard and print checks.

### 2026-12-10 (the look inside the app) · Dakshan
- Warmed Tailwind's greys and white in `index.css` (so every page changed), serif for headings, restyled Today rows and
  the case page (`CaseDetail.jsx`). No change to routing, approvals or data.
- Clicked one case through approve, shop reply, hand-off and CA decision at 1366 wide; checked Today and a Tamil case
  at 390; spot-checked Reconciliation and Owner view. "Approve" stays on screen at 1366 x 768.
- Unverified: the printed evidence pack, keyboard-only pass, load speed, the other data pages one by one.
- Next: owner view and client pages if the owner wants them restyled; dark appearance not started.

### 2026-12-10 (landing look) · Dakshan
- Redesigned the landing page (`Landing.jsx`, the landing block in `index.css`); added `demo.ARRIVED` and
  `demo.STILL_COMING` for the "try a reply" buttons. The 33 sample replies read as intended on a live model; the
  offline demo reads them too (tested).
- Checked in a browser at 1440, 1366 and 390 wide, and with reduced motion. 668 tests pass.
- Unverified: native wording; load speed with the new heading font (no Lighthouse run); keyboard-only pass.
- Next: the owner's view of the new look, then carry it into Today and the case page. No dark appearance yet.

### 2026-12-10 (open items) · Dakshan

- **Changed:** line, total and words checks; HSN rate card; one message per supplier; non-approvers see "Waiting for
  the CA"; landing without JavaScript; translation and number-guard fixes; two rule cards corrected from official
  text ([legal-check.md](docs/legal-check.md) section 4). Live Kannada: typed replies 6 of 6 read right, synthetic
  voice 2 of 2. **Not committed.**
- **Lyzr run live (later the same day):** translations in kn/hi/ta, 18 of 18 typed replies and 5 of 5 Ask questions
  right, 3 to 7 s a call, 0.72 credits for all the testing. One fix: line breaks inside Lyzr's JSON.
- **AI wording tuned:** through Lyzr, 24 of 24 hard replies and 10 of 10 new ones, 10 of 10 Ask questions, 19 of 20
  translations on the first try. Gemini's free tier hit its rate limit after about 15 quick calls, so it was checked
  on a dozen replies only. The recorded demo messages are still from the old wording.
- **Not checked:** a real person's voice, a Lighthouse score, a real phone, native speakers on the new wording.
- **Noticed:** on reload the app asks for a few pages' data once without the client in the address (404), then again
  correctly. Older than this work.
- **Next:** review and commit; then native speakers, CA ask, real bills, phone session.

### 2026-12-10 (UI pass over every page) · Dakshan
Fewer choices per screen; invoice-first Today, cases, search and reconciliation; phone bottom bar, one type scale,
44px controls; owner accounts open on the owner view (631 tests, frontend tests and build pass; checked headless at
1440, 390 and 360px in the offline practice). **Not committed.** **Unchecked:** a real phone, Safari, a real-mode
owner sign-in in a browser. **Not done:** dark appearance. **Next:** review, commit, PR, then click through the demo.

### 2026-12-10 (landing page) · Dakshan

- **Changed:** new `Landing.jsx` (one invoice slip, per language; real case link); `/api/demo/samples` also sends
  supplier, invoice number, date and value. Checked at 1440×900, 390×844 and 360 px in all 11 languages, by keyboard,
  with reduced motion and with the samples blocked.
- **Not checked:** on a real phone; the follow → approve → reply → decision → audit walk (those pages are unchanged).
- **Noticed:** a W1 draft names the owner as approver, but with team roles only the CA can approve.
- **Next:** review the page; then Today and the case page.

### 2026-12-10 (demo-day history) · Dakshan

- **Changed:** in the demo, case history, the audit trail and reply times are stamped on the demo date (19-11-2026)
  at the real time of day (`graph.stamp`). The product keeps the real date. Test in `test_agent.py`.
- **Next:** the landing page and UI polish; then record.

### 2026-12-10 (G3) · Dakshan

- Branch `dakshan/g3-team` (on top of `dakshan/g2-returns`): team and roles (members table by email; assistant works
  every client, outward actions refused; owner one client, read-only; practice demo can be tried as an assistant);
  file preview before an upload replaces anything.
- **Not checked:** an invited person signing up on the hosted product; the owner's view across every page (Ask,
  calculations and reading work; the router refuses every other change).
- **Next:** landing page and UI polish before recording; G4 per PLAN.md.

### 2026-12-10 (G2) · Dakshan

- Branch `dakshan/g2-returns` (on top of `dakshan/g1-trace`): GSTR-3B draft (Table 4(A)(5) = Return pack Ready to
  claim, other lines labelled "No data in Vouchsafe", tables 3.1–6.1 say what they need); draft an e-way bill from a
  bill with three new cards (`ewb.vehicle_no`, `ewb.pin`, `ewb.distance`), all marked verify before release except PIN.
- **Not checked:** the bulk-upload JSON against the portal's own schema validator (field names follow the NIC bulk
  format as we know it); the 10% over PIN-to-PIN distance check (needs the portal's distance).
- GSTR-1 stays "later": no sales register in the data.

### 2026-12-10 (G1) · Dakshan

- Branch `dakshan/g1-trace` (on top of `dakshan/before-recording`): Trace a bill; credit at risk by age on Vendor chase;
  the bill review's checklist with two new cards (`gst.hsn_digits`, `ewb.threshold`); installable app; click-through
  #2 (samples only in their own client, failed photo keeps its file name and failed check) and #8 (who caused each
  history line).
- **Not done in G1:** quantity × rate, line totals and amount in words (the reader must extract line items and the
  amount in words: a prompt change and a fresh live run on the 40 photos, best done with someone watching the
  accuracy figures); HSN against the GST rate (needs a checked HSN→rate table).
- **Not checked:** install on a real Android phone; the service worker on Render (HTTPS).
- **Noticed, fixed later the same day:** case history times were the server's clock (10 Dec), not the demo date (19 Nov).

### 2026-12-10 (before recording) · Dakshan

- **Demo date moved from 26 Nov to 19 Nov 2026**, the day before October's monthly GSTR-3B is due: Today read
  "GSTR-3B 6 days ago" for most clients (a practice behind on filings); it now reads "GSTR-3B in 1 day". 19 Nov is
  the first day of `itc.evidence_pack@2`, so the W3 pack is unchanged. `data.py`, `synth/practice.py` and every
  practice client's `scenario.json` carry the date; DEMO.md says 19 Nov.
- Ask's at-stake answer ends with a total row that matches the sentence; each row opens the Return pack.
- E-way: the three checks are named at the top, each result has Pass / Fail / "Until <date>", and *Try a sample trip*
  fills the form.
- Landing: *Follow this invoice* under the phone opens that client's case in the visitor's own practice copy.
- **Not checked:** the demo on Render after merge. Click-through findings #2 and #8 are still open.

### 2026-12-10 (click-through fixes) · Dakshan

- Fixed four issues found clicking through the demo, each confirmed in the code first (bill-inbox example that
  wrote data, Impact hiding a loss, Audit empty filter, raw reply label on Today).
- **Not done from the same pass:** Ask's at-stake table missing the portal-only line (#3, unchecked); E-way naming its
  three checks and a sample trip (#9); a landing "Follow this invoice" button (#10); samples tied to their own shop
  and failed reads keeping the filename (#2); per-event attribution in the case history (#8).

### 2026-12-10 (TDS page) · Dakshan

- Theme 3.1 names TDS in its first line and the app showed none. New *TDS* page under Tools runs the two TDS rule
  cards through `RuleForm` (new `initial` prop so "Contractor has given a PAN" starts ticked, as the rule assumes).
- **Not done:** TDS isn't tied to the shop's own payments (no contractor bills in the sample data); rent TDS isn't modelled.

### 2026-12-10 (fast first load) · Dakshan

- The demo server keeps one practice copy built ahead (`make_spare` in `workspaces.py`, started from the lifespan
  when `warm=True`); `/api/demo/start` hands it over and builds the next one `SPARE_AFTER` (90 s) later. Locally the
  first visitor's Today: 0.02 s with the spare, 4.2 s without. New test counts builds to prove the spare is used.
- **Unverified:** Render timings and memory with the extra copy (one more of about 17 MB). A visitor in the first
  ~30 s after a deploy still waits while the spare finishes building.

### 2026-12-09 (fixes from ChatGPT's re-review) · Dakshan

- ChatGPT re-reviewed the old single-shop build; its Portfolio crash and "14 vs 6" were already gone on main. Fixed
  what still held: Today's GSTR-3B dates link each client's own return pack (a page link with `?client=` now switches
  client); IMS buttons read "Record: … in IMS" and say the CA applies it on the GST portal; Still missing uses Book
  GST / GSTR-2B GST / Held back; Return pack's "Claimable as filed, if your CA agrees"; Today rows don't repeat who.
- **Not done:** Today's layout (one primary count, quieter totals strip) beyond the row text; on the demo date most
  clients show GSTR-3B "6 days ago", which a visitor may read as a practice behind on filings.

### 2026-12-09 (first-load messages) · Dakshan

- #92 and #93 merged and live. On Render, Today's first load took about 7 s and a client's first case about 10 s
  (about 0.2 s after). Today and the case panel now say they're loading instead of showing an empty panel.
- **Not checked:** the timings again on Render after this deploy. Opening the demo once before a demo session still
  avoids the wait.

### 2026-12-09 (whole practice, phase 3: languages, landing, guide) · Dakshan

- Branch `dakshan/practice-languages`, stacked on `dakshan/practice-server` (#92). Merge #92, then this, back to back.
- Every message any practice case can send is recorded in every language (`uv run python -m gstagent.practice
  --record`: fictional data, figures and IDs masked, kept only if the number guard passes); a test fails if one is
  missing. The landing's phone shows a different client per language (`/api/demo/samples`); its buttons open Today.
- The demo guide picks its cases from Today (`frontend/src/guide.js`), one workflow per client; `docs/DEMO.md` is
  rewritten around Today. The Conversations example is gone. Nothing is wired to one case any more.
- Review (fresh, whole branch): no critical findings. Fixed: the guide's W1 now picks a client in the stage's
  `--lang`; the landing phone hides itself if its samples fail; Reset during the guide no longer leaves an empty case
  panel; English gets its own client on the phone; English is the phone's first tab; Odia's HTML tag is `or`.
- **Left:** the guide's W2 pick can't tell a supplier who will file from a silent one (today it lands on one who
  will; if those cases are used up, "A day passes" may not close it). The "different amount" step depends on
  `today.py`'s English wording.
- **Not checked:** memory on Render; the stage flow with the real phone; native-speaker checks of the new
  translations (machine-made, number-checked only).

### 2026-12-09 (whole practice, phase 2: practice server) · Dakshan

- Branch `dakshan/practice-server`. The public demo is now a sample CA practice: no sign-in, each visitor gets a
  private copy of 15 clients (`/api/demo/start`), every client and case opens, Today and Portfolio span the practice on
  the demo date (26 Nov 2026). Built on real mode (`make_real_app(..., practice=...)`), workspaces in demo mode.
- Each client starts mid-month: `practice.json` `start` says how far each case is moved, through the workspace's own
  buttons (`practice.start_up`). Reset puts the whole practice back. A day passing works for any shop's supplier.
- Limits: 12 live copies (when full, the copy clicked least recently makes room; its tab reloads into a fresh one),
  10 a day per address, dropped after 2 h without a click (polling doesn't count). Measured: a copy is about 17 MB
  and 1 s to build; `main()` warms a new copy in the background, and a build never holds up other visitors (4 warming
  at once: slowest other request 139 ms).
- Stage (`--channel telegram`): the start-up never messages the phone; a reply goes to the case asked last.
- **Hold the merge for phase 3:** the landing page, demo guide and Conversations still link to the sample's fixed
  case ids. New clients' messages are in English until phase 3 records their translations.
- **Not checked:** the Docker image's memory on Render; the stage flow with the real phone.

### 2026-12-09 (whole practice, phase 1: client data) · Dakshan

- Branch `dakshan/whole-practice`. The demo stops being one shop and one invoice: design in
  `docs/superpowers/specs/2026-12-09-whole-practice-demo-design.md`, plan in
  `docs/superpowers/plans/2026-12-09-whole-practice-demo.md` (3 phases).
- Phase 1 done: `synth/practice.py` writes a full client folder from a short spec; `data/synthetic/practice.json`
  lists the 15 clients (Sri Lakshmi keeps its own files); 14 generated folders in `data/synthetic/clients/` with 58
  seeded problems across W1, W2 and W3. Tests check each client's matcher results, that each problem opens a case
  on 26 Nov 2026, that every GSTIN is valid and one party, and that the folders match the generator.
- The app doesn't use these folders yet. **Next (phase 2):** measure memory for 15 workspaces on the Docker image
  first, then the practice server.

### 2026-12-09 (view transitions) · Dakshan

- Branch `dakshan/view-transitions`. Page changes and case opens use view transitions: one shared hashchange listener
  in `pages/Today.jsx` (`useHash`, `transition()`), the case panel slides when a different case loads (`App.jsx`),
  CSS in `index.css` before the reduced-motion block. Clicked through Today → case, case → case, Back, a filter and
  Portfolio at 1440 px and a narrow pane: no console errors.
- Rebased on main after #89 (Portfolio fix); Portfolio clicked through again on the rebased build.
- **Not checked:** reduced motion in a real browser (the code skips transitions when it's set); Safari and Firefox.

### 2026-12-09 (Portfolio crash) · Dakshan

- Branch `dakshan/portfolio-fix`. Portfolio crashed on every open (`retry={load}` with no `load` in `pages/data.jsx`),
  on main and the public demo since the empty-state work in Phase H. It now has its own `load`, so the page and its
  Retry work. Checked in the offline dashboard: the page and its 15-client table render, no console errors.

### 2026-12-09 (Phase H7c: session line, reconcile chart) · Dakshan

- `SessionLine` in the shell, `BarChart` + `?status=` on Reconciliation, "A bill already reviewed" in the bill inbox.
  506 tests. Stacked on #87. **Phase H is built (H1 to H7).**
- **Not built:** "A bill we haven't labelled" (needs an unlabelled synthetic photo; `data/accuracy` is not in the repo
  and the offline demo can only read recorded fixtures) and the human correction shown on a reviewed bill (there is
  no correction record in the code yet). Both need new data, not a page change.
- **Not checked:** real mode; the session line's language after a Settings change on a phone.
- **Demo guide click-through (done, offline, on the H7c build):** all 14 steps ran. Each step's button was found,
  highlighted and pressed in order (steps 1, 9 and 14 have none): W1 and W2 B029 end resolved, W3 waits for the CA, the
  read-back prepared, sent and confirmed. No server errors. Not covered: a real phone/voice reply, screen readers.
- **Next:** Dakshan merges #72 to #88 in order.

### 2026-12-09 (Phase H7b: tool pages) · Dakshan

- Supplier problems and latest contact (`suppliers_api.page`), deadline rule card and client (`deadlines_api`), 37A
  from a case, e-way trip form. 506 tests. Stacked on #86.
- **Not checked:** real mode. The e-way trip form skips the vehicle-number fields the plan listed: none of the three
  rule cards it runs uses them (the vehicle check stays under "Other e-way checks").
- **Next:** H7c (`dakshan/page-fixes-settings`).

### 2026-12-09 (Phase H7a: records pages) · Dakshan

- Who acts, IMS panel context (`/api/ims` rows carry `case_id`, `recommendation`, `last_reply` for W1 cases), audit
  columns and filters, conversations example. 504 tests. Stacked on #85.
- **Not checked:** real mode; the IMS "reason required before saving" is the server's existing check (Reject and
  Pending), not a new field rule.
- **Next:** H7b (`dakshan/page-fixes-tools`), then H7c.

### 2026-12-09 (Phase H6: motion and rules) · Dakshan

- Tokens, removals, dialog/popover enter and leave, one reduced-motion block (`index.css`); `Badge` lost `pulse`.
  H6.4 (view transitions) skipped on purpose. Stacked on #84.
- **Not checked:** reduced motion in a browser (the Playwright tool here has no Chrome; I checked that the block is
  the last style rule, not its effect); Proof dialog focus return; real mode.
- **Next:** H7 (page fixes), from the plan.

### 2026-12-09 (Phase H5: Ask during real work) · Dakshan

- `assistant.answer()` returns `sources`, `rows`, `scope`; `Ask.jsx` (suggestions by page via `askSuggest.js`, Retry,
  request ids, table, sources); `DataTable` `rowKey` and `?row=`. 503 tests. Stacked on #83.
- **Not checked:** real mode Ask against a signed-in client; screen reader on the answer announcements; the
  *Answered in {language}* line in non-English answers (it names the answer language only).
- **Next:** H6 (motion and rules), from the plan.

### 2026-12-09 (Phase H4: first use) · Dakshan

- Landing (`FIRST_CASE`, guarded by a test), sign-in heading and Today welcome line, bill-photo summary card, W1 quick
  reply notes, DataTable `emptyAction` and "No rows match", `Page` `retry`, client setup defaults and steps. 502 tests.
  Stacked on #82.
- **Not checked:** the 14-step demo guide clicked through (its buttons are not in the folded section); client file
  uploads end to end in real mode (not changed, the screens before them were).
- **Next:** H5 (Ask), from the plan.

### 2026-12-09 (Phase H3: the case first) · Dakshan

- Phone opens the case first, Back keeps the filter (`#cases?show=`); tools folded; `nextStep().turn/blocked`, status
  icons, closed-case end state with `nextHref`; `/api/owner` `saved_lang`, Settings language fixed; Owner view
  language select (`vs-owner-lang`), drafts first with recipient. 501 tests. Stacked on #81.
- **Not checked:** the 14-step demo guide at 1366 (its details section opens while the guide runs, by design, but I
  did not click through all steps); forcing `needs_retry`; real mode.
- **Next:** H4 (first use), from the plan.

### 2026-12-09 (Phase H2: work queue and navigation) · Dakshan

- Today leads with what can be opened (`openable`, `scope` in `/api/today`); filters in the address (`route.js`:
  `splitHash`, `setHashParam`, `safeDecode`); Portfolio `why` and `link`; the *More* menu (native popover) and Ctrl K
  (`search.js`, `aliases.js`) in `Shell.jsx`. `npm test` runs the frontend tests. 500 tests. Stacked on #80.
- **Not checked:** real mode in the browser; a screen reader on the search list.
- **Next:** H3 (the case first on a phone), from `docs/superpowers/plans/2026-12-09-ui-upgrades.md`.

### 2026-12-09 (Phase H1: one set of money words) · Dakshan

- New plan for the UI and workflow upgrades: `docs/superpowers/plans/2026-12-09-ui-upgrades.md` (phases H1 to H7,
  one PR each, written so a second agent can follow it). H1 done here: `credit.breakdown()` names every money total
  once and every page reads it (Return pack, Owner view, Reconciliation, Cases, Impact, Ask). TSW/1489's ₹8,100 is
  *claimable as filed* and shown, not added to the claim total: the read-back's recorded translations depend on its
  exact text. 497 tests. Stacked on #79.
- **Not checked:** real mode in the browser (same code path, tested through the API only).
- **Next:** H2 (work queue and navigation), from the plan.

### 2026-12-09 (review fixes for the Phase G stack) · Dakshan

- A review of #72 to #79 found three bugs, each fixed on its own branch and merged forward (no force-push):
  the public demo kept every uploaded photo in memory (now the latest 20, `DEMO_PHOTOS`; the review says when a
  photo is gone); a cancelled supplier's W3 case (GSTIN only) never showed on their supplier page (now matched by
  GSTIN); replies in Conversations and on the supplier page named the supplier even when the shop answered (now
  the person asked, in their language). 487 tests.

### 2026-12-09 (UI pass 4: loading placeholders) · Dakshan

- `DataTable.jsx`: four `.skeleton` rows while loading, in a `role="status"` with a hidden "Loading…". Checked with a
  slowed fetch: placeholders while waiting, rows after.

### 2026-12-09 (UI pass 3: counting tiles, journey) · Dakshan

- `StatTile.jsx`: whole numbers count up once (requestAnimationFrame, plus a timer that always sets the final figure:
  a hidden tab paints no frames); the animated digits are `aria-hidden`, the real value is in `sr-only`. Off under
  reduced motion. `Journey.jsx`: staggered steps, colour transition.

### 2026-12-09 (UI pass 2: landing page) · Dakshan

- `Landing.jsx`: `.hero-glow` behind the hero, `animate-float` on the phone, scroll reveal (`data-reveal` and
  `.reveal-group`, one IntersectionObserver; everything shown without it, under reduced motion and in print), lift on
  the main button. 485 tests.

### 2026-12-09 (UI pass 1: motion) · Dakshan

- `index.css`: `.stagger` (children fade up 40 ms apart), `.bar-grow` (SVG bars scale in), row hover tint, all off
  under `prefers-reduced-motion`. Used on the data pages (`Page` fades in), Portfolio, Supplier, Settings, Impact and
  Today. No new dependency. Tests unchanged (485).
- **Not checked:** low-power laptops (animations only touch opacity and transform).

### 2026-12-09 (Phase G 4: settings page) · Dakshan

- **Settings** (`#settings`, group *Admin*; `GET /api/settings` per client): business details, people asked and
  their languages (from each case's `to` and `lang`), the AI in use (`llm.provider()`, `LLM_MODEL`, `PAID_LLM`) with
  the paid-key note; real mode adds invite-only or open sign-up and the People screen (`People as="section"`). The
  codes in `SIGNUP_CODES` are never sent to the page: any signed-in CA could read them. 485 tests. Phase G built
  (#72 to #75, to merge in order).
- **Not checked:** a server with a live AI key and `PAID_LLM=yes` (only the offline label was seen in the browser).

### 2026-12-09 (Phase G 3: supplier page) · Dakshan

- **Supplier page** (`#supplier/<name>`; `GET /api/suppliers/<name>`, `suppliers_api.page`): bills with where each
  appears, "n of m also in GSTR-2B", open cases with `stake()` and their total, every message and reply on their
  cases (`all_messages()`, shared with Conversations). Vendor chase rows link to it. 483 tests.
- **Not checked:** a supplier with replies over Telegram (no bot in this run); suppliers are keyed by the name on
  the bills, as Vendor chase already was.

### 2026-12-09 (Phase G 2: bill review) · Dakshan

- **Bill review** (`#bill/<id>`; `GET /api/bills/<id>` and `/api/bills/<id>/photo` in `dashboard.py`): the photo
  beside the fields read from it (unclear ones blank and marked: null or under the validator's `MIN_CONFIDENCE`), the
  GSTIN check, failed checks, the GSTR-2B match and the case link. The server now keeps each photo (`s["photos"]` in
  the demo; `<db>.photos/<id>` in real mode) and its read in `s["reads"]` (saved with the other photo data). A photo
  that needs a re-snap gets an id too (`U001`), so it can be reviewed. 481 tests.
- **Not checked:** a PDF bill (it shows a link instead of the picture); a real phone photo.

### 2026-12-09 (Phase G 1: Portfolio priority board) · Dakshan

- **Portfolio** now opens with tiles and two charts: clients by priority (GSTR-3B past due with cases on you, due
  within 7 days, cases on you, waiting on others, nothing open, not opened yet) and open cases by type (W1, W2, W3)
  across clients. A priority bar filters the list; each chart has *View data table*. Figures from `portfolio.board()`
  and each row's `priority`; the fictional clients now carry a type per case. 479 tests.
- **Not checked:** a CA with many real clients (checked with one sample client in real mode).

### 2026-12-09 (Ask Vouchsafe) · Dakshan

- **Ask** (button in the menu on every page; `assistant.py`, `POST /api/ask`, `components/Ask.jsx`): the CA's
  questions about the client on screen. The AI (live) or a keyword match (offline) only picks which question it is:
  GST in question, what can be claimed, what needs you, a supplier's or invoice's cases, missing bills, due date. The
  answer is written in Python from computed figures, passes the number guard and links to its page. Asked to file,
  pay, send or reject, it says who does it and where. Anything else: it says what it can answer. The AI sees only the
  question (IDs masked) and supplier names. Answers in any of the 11 languages through the checked translation
  (offline: English with a note). 476 tests.
- **Not checked:** the live router with a real key (tested with a recorded reply only); a translated answer live.

### 2026-12-09 (GST at stake and case journey, from the handover) · Dakshan

- Ported two commits that were only in the older copy (`dakshan/money-up-front`, `dakshan/case-journey`):
  the case list shows the GST at stake on each open case and the open total (`stake()` in `dashboard.py`; W1 facts
  now carry the portal bill's `tax`, W3 its `exposed_tax`), and each case shows a four-step journey strip
  (`components/Journey.jsx`). The plain-word audit trail from that commit was already on main. 468 tests.
- **Not checked:** real mode (cases opened before this keep no W1 `tax`, so they show no amount).

### 2026-12-08 (#57 review fixes landed) · Dakshan

- #57 was merged without its 7 review fixes (commit `fdf516b`, from Shai's handover). Applied them on top of main:
  a photo bill later in the register keeps one case; a current-month GSTR-2B with only amendments is refused; the
  read-back's "other bills" leaves out earlier months; a typed reply keeps its author if the step fails; a
  cancelled-supplier report needs bills on or after that date. 466 tests.
- **Still not on main from the handover:** GST at stake per case in the case list (`dakshan/money-up-front`) and the
  case journey strip (`dakshan/case-journey`); both only in the older copy's bundle.
### 2026-12-08 (page tabs) · Dakshan

- **Tabs of open pages** (`components/Tabs.jsx`): every page and case opened gets a tab above the page, with a
  close button; Today stays first. Each client keeps its own tabs in the browser, so they survive a reload. A tab
  only remembers the address, so switching back opens the page fresh. Arrow keys move between tabs and Delete
  closes one. Hidden on phones (the menu row stays). Picking a case now changes the address, so Back works too.
- **Not checked:** real mode with two clients in a browser (the tabs are stored per client).

### 2026-12-08 (reconciliation summary) · Dakshan

- **Reconciliation** now opens with a summary: per status, bills, taxable value and GST in the books, in GSTR-2B
  and the difference (books minus 2B), with a total line. A status opens its invoices below
  (`reconcile_api.summary`, in `GET /api/reconcile`). 461 tests.

### 2026-12-08 (Impact page) · Dakshan

- **Impact** (`#impact`, `GET /api/impact`, `impact.py`): what Vouchsafe did for the month, counted from the cases
  (bills checked, credit ready to claim, follow-ups, credit at risk, messages approved and sent, replies, cases
  settled). Each figure gives its method and sample size, and the page says whether it is the demo or a real client.
- "With a real CA" says *not measured yet*; put the field-run minutes there once the run is done.
- The time-saved estimate is worked out on screen from three numbers the CA can change, and is labelled as an estimate. 460 tests.

### 2026-12-08 (bill inbox, return pack bills, W3 checklist) · Dakshan

- **Bill inbox** (`#bills`, `GET /api/bills`): every bill photo with what came of it (matches GSTR-2B, case open,
  the missing bill for a case, or "needs a clearer photo"). The demo has three sample buttons; real mode has none.
- **Return pack**: each bill count opens its bills, with *Open case* where a case holds them. The matched count now
  comes from the read-back, so both say 31 bills, ₹1,61,970.50 (it said 34 before).
- **W3 case**: an evidence checklist, one row per document with how many of the exposed bills have it. 458 tests.
- **Not checked:** a real phone photo through the inbox (only the samples, offline).

### 2026-12-08 (case links and supplier replies) · Dakshan

- "Open case" on the data pages always opened client 0; it now opens the case of the client on screen
  (`caseHref` in `api.js`), and a data page reloads its rows when the client changes. Checked in real mode with two
  clients holding the same invoices: the link, a reload and Back all stay on the right client.
- Conversations now shows a supplier's reply (kept as a note on its W2 case), as Today already did. 455 tests.
- **Not checked:** a real supplier reply over Telegram (no bot in this run).

### 2026-12-08 (pages merged with main) · Dakshan

- Branch `dakshan/merge-pages`: Shai's stacked #58–#62 plus `main` (#57). Conflicts: `readback.py` keeps Shai's
  `items()` (the Owner view uses it) with #57's fixes (an invoice the CA rejected is never claimed when its bill comes
  later; "not chased yet" bills listed); `workspaces.py` keeps the shared `my_clients()` with #57's client names and
  one today for every row. 453 tests, build clean.
- Clicked through offline (demo): all 14 menu pages load with no console errors and no failed calls; none scrolls
  sideways at 375px. Owner view in Tamil, Hindi, Bengali and Odia; W1 approve shows in Conversations and the audit
  trail; late-fee and e-way checks give answers.
- Then fixed what the click-through found: Conversations shows who the message went to and the message itself;
  Deadlines says "N days late"; rule forms use plain labels and Yes/No; the audit trail says what happened in words
  (the recorded text stays beside it).
- Real mode, offline (`--real`): signed up, added a client (Marathi) with GSTR-2B and register, all 14 pages read that
  client's own data (`/api/w/<id>/`), W1 approve shows in Conversations and the audit trail and survives a restart.
  Fixed: the Owner view opened in English; it now opens in the owner's own language (the server's, not a choice saved
  for every client). Fixed: the real-mode client bar ran off a phone screen (also on `main`); none of the 14 pages
  scrolls sideways at 375px now. **Not checked:** live AI, Telegram, the W3 report on these pages. Offline, a message
  to the shop still has English parts ("Reply: arrived, ...") until the live translation runs.
- **Not built:** Bill inbox page, Impact, Settings, Ask.

### 2026-12-08 (every language in the demo) · Shai

- Bengali, Telugu, Marathi, Gujarati, Malayalam, Odia and Punjabi showed English in the offline demo; recorded with
  `language.translate` and its checks (free tier, fictional data). Odia is tagged `or` on the pages. **All recorded
  translations need a native-speaker check.** Later drafts (after replies) can still show English offline.

### 2026-12-08 (foundation, backend modules, data pages) · Shai

- Shared `DataTable` (search, sort, CSV, Print), `SidePanel`, `RuleForm`; Noto Sans per script; recorded translations
  in the offline demo. Backend: `rules_api`, `reconcile_api` (with IMS board), `suppliers_api`, `deadlines_api`,
  `audit_api`, `conversations_api`; new card `gst.late_fee`. Pages for each in the menu.
- **Needs CA check:** `gst.late_fee`, what "partly matched" means, IMS board, return pack, 37A and notices.
  **Needs native-speaker check:** recorded Tamil, Hindi, Kannada. **Tone check:** vendor chase page.
- **Not built:** row selection and bulk actions, server pagination, Impact and Settings pages, People and Proof as
  pages, messaging a vendor from the chase list (messages stay on the case), axe scan.

### 2026-12-08 (Owner view) · Shai

- `owner.py` + `owner_lines.json`, `GET /api/owner`, `/api/owner/speak` (live only), `pages/OwnerView.jsx` at `#owner`.
  Recorded lines: Hindi, Tamil, Kannada, **written by an AI: needs native-speaker check**. Other languages show English
  offline with a note, and are translated live. Live audio not tried (no Sarvam call made).
- **Next:** foundation (tokens, shared table parts, recorded demo translations).

### 2026-12-08 (Cases page finished) · Shai

- On Dakshan's WIP: one primary button per case (Accept and Reject are never the highlighted one), case note behind a
  disclosure, action buttons pinned on wide screens, *Check again* on the case itself, demo guide says "Do this" and
  says when its button is not on screen yet. W1, W2, W3 clicked through offline.
- **Next:** Owner view.

### 2026-12-08 (app shell and page registry) · Shai

- `frontend/src/pages.js` (a new page is one line), `components/Shell.jsx` (left menu, Ctrl K page search, tab title and
  heading focus on page change), `route.js` (`node src/route.test.mjs`), `ui/PageHeader.jsx`. Projector fixes from #53
  carried over without its paper look; the pinned action buttons are left to the Cases page work.
- Stacked on #58 (Today). **Next:** Cases page (`dakshan/cases-page`); design tokens and shared table parts after.

### 2026-12-08 (Today page: rebased onto main) · Shai

- Rebased onto main after #54–#56. In the demo, Today's case links and *Sample shop's cases* now open the sample
  workspace, not the landing page. 435 tests, build clean; checked at 375px (no sideways scroll, no console errors).
- **Next:** shell and `pages.js` (#53), which also adds a way back to Today from the workspace.

### 2026-12-08 (Today page) · Dakshan

- `today.py`, `GET /api/today` (demo and real), `frontend/src/pages/Today.jsx` at `#today`, 5-line hook in `App.jsx`.
  428 tests. Checked at 1366px in the browser; 375px not checked yet. Next: one `pages.js` line once Shai's registry lands.
### 2026-12-08 (review of the dry-run fixes) · Shai

- Fixed: a photo bill later in the register keeps one case; amendment rows count only in a later month's GSTR-2B; the
  read-back's "other bills" leaves out earlier months'; a typed reply keeps its author if the step fails; a cancelled-
  supplier report needs bills on or after that date and a workspace that can open, and is written under a lock.

### 2026-12-08 (real-mode month dry run) · Dakshan (with Claude)

- Ran one whole month in real mode (`--real`, offline) on `main` after #56: sign up / in / out, add a client, upload
  GSTR-2B and register, W1 (never ordered → CA rejected), W2 (3 checks → CA kept Pending; a corrected GSTR-2B settles
  it), W3 on the sample client, read-back + owner's yes, IMS list, portfolio, a second client and a second CA
  (isolation holds), restart, backup → restore → start. Branch `claude/month-dry-run-2bb19b`, PR "Real-mode month dry run: fixes".
- Fixed: photos, notes and the owner's yes lost on restart; typed replies not attributed; a rejected invoice counted
  in the read-back once its bill arrived; portfolio names and days left; Hindi preselected on Add a client.
- Added: the CA reports a supplier the GST portal shows as cancelled (client's Files screen, `POST
  /api/clients/<id>/cancelled`); a W3 case opens over that client's own bills (W3 used to read the sample's books).
  The report is in the case history with the CA's name. It can't be taken back; the CA closes the case. 435 tests.
- Banner: a real client's no longer says "fictional data" (one line in `App.jsx`, Shai's shell).
- GSTR-1A amount fixes: a later month's GSTR-2B now closes a W2 amount case too, from `b2b` or `b2ba` rows.
  **Unverified:** which section a real GSTR-2B download uses for a GSTR-1A correction; check one real download.
- The read-back now lists the "not chased yet" bills (count and GST) under "Not claimed for now".
- IMS list: W2 amount cases show the value the supplier filed (cases opened earlier still show "—"). 439 tests.
- Unverified: Telegram and live AI in real mode (no keys in this run); printing the W3 pack on paper.

### 2026-12-08 (Phase 4 go live: deploy files) · Dakshan

- `deploy/compose.yml` + `deploy/Caddyfile` + `docs/deploy.md` (Oracle Cloud free VM), `gstagent.backup`, and the
  public-host rule for the product (invite codes; paid key for AI). Tested with plain Docker: HTTPS through Caddy,
  wrong invite code refused, Secure cookie, sample client, backup archive. Compose itself not run locally (not installed).
- **Next:** Dakshan creates the Oracle VM and follows `docs/deploy.md`; needs a paid AI key and the product's own bot.


### 2026-12-08 (CA portfolio data, redesign step 2) · Dakshan

- `portfolio.py` + `GET /api/portfolio` (demo and real mode) and `data/synthetic/portfolio.json` (14 fictional
  clients). `deadlines()` now uses `portfolio.gstr3b_due`, so the GSTR-3B date logic lives once. 423 tests.
- No screen yet: the portfolio page waits for Dakshan's design brief (a ChatGPT description of recorded UI clips).
  Shai is building an assistant bot; this change keeps to its own module to stay clear of it.

### 2026-12-08 (landing page, redesign step 1) · Dakshan

- `frontend/src/components/Landing.jsx`: the public demo now opens on a landing page (story, phone with the recorded
  translations, all 11 languages, live accuracy numbers, Proof). `App.jsx` changes by a few lines only (`#demo` opens
  the workspace), to keep clear of `shai/ledger-demo`. Checked at 1366 px and 375 px, no console errors, 418 tests, smoke OK.
- Redesign plan (10 sections): landing, CA portfolio, cases, conversations, bill inbox, owner page, read-back + IMS
  list, people, proof, history + costs. Our look is built on the conversation (phone thread, own language, voice),
  not paper and stamps. Next: the app shell from #53, then the portfolio view.

### 2026-12-08 (keep the public demo awake) · Dakshan

- `.github/workflows/keep-demo-awake.yml` opens https://vouchsafe-demo.onrender.com every 10 minutes (a first visit
  took 53 s on 8 Dec). Runs only once merged to `main`; can also be started by hand from the Actions tab.
- Unverified: that Render never sleeps between visits. A free Render workspace gets 750 hours a month, so keep the
  demo as its only free always-on service.

### 2026-12-05 (a real month, done right) · Shai (with Claude)

- Branch `shai/real-month` (draft PR #52). Fixes for what would break on a CA's real month, found by a code review:
  the number guard (translations never see figures; `Rs.83160`, `₹1 lakh` and a dropped amount are now caught);
  a real client's text reached the free AI tier through the People page (fixed: the paid-key check sits where a
  workspace is built); suppliers were chased before they were late and about other months' bills (now: only after
  their GSTR-1 date, only this month, each skipped bill listed with its reason); re-uploads deleted every case
  (now merged, history kept); multi-rate register rows gave false mismatches (combined); multi-rate bills, freight
  and round-off failed the photo checks; a bill in another GSTIN went through (stopped).
- New: Check again; a later month's GSTR-2B closes late-reported bills; IMS list to apply on the real portal;
  approvals record who pressed them; links expire (48 h) and can be unlinked; `SIGNUP_CODES` (Phase 4's invited
  CAs); one-tap shop answers in the demo; Proof page; accuracy `--hard` and `--baseline` with silent errors.
- Checked: 396 tests, `npm run build`, offline dashboard clicked through (W1 still coming → IMS list; W2 Check
  again; Proof page), no console errors. **Not checked:** the 14 Demo guide steps end to end after these changes,
  a live Telegram run, the live accuracy runs (`--hard --baseline`, needs a key; fictional bills, so free tier is
  fine). Real-mode W2 cases need `supplier_filing=monthly` or the supplier's other bills in GSTR-2B, else they
  wait as "not late yet" until the quarterly date: tell the field-run CA.
- **Second round, same day:** the owner approves on their own phone (Telegram buttons); send a supplier message
  yourself on WhatsApp (real mode); staff answers *part came / sent back / another branch*; PDF bills. All 14 Demo
  guide steps walked in the browser (step 2's photo through the API): two fixes (A day passes after Check again;
  no WhatsApp button in the demo, its numbers are made up). Re-checks run only when a GSTR-2B is uploaded.
- **E-invoice QR check** added (packages `zxing-cpp`, `pillow`): fills blanks, stops contradictions; signature not
  verified, PDFs not scanned for a QR.
- **Third round:** cost meter (tokens and voice per case; rupees only from set prices), café helper visits and
  earnings (`CAFE_FEE_PER_VISIT_INR`), case history with a hash-chain fingerprint, Excel (.xlsx) registers.
  Still to do: fill the `PRICE_INR_...` settings from the providers' price pages; the meter resets on restart.
- **Accuracy, live on the free Gemini tier (fictional bills):** standard 40 photos: 594/600 fields, 0 silent
  errors. Harder 40 (faded, creased, dark, blurred): 564/600 fields; silent errors 3/40 with our checks vs 10/40 for
  a plain one-prompt reader with no checks. Published in `src/gstagent/published/accuracy/` (the Proof page).
  The 3 that slipped: two dates misread the same way twice (printed and ISO), one buyer GSTIN misread.
- **Next:** merge after review; tell the field-run CA about `supplier_filing`.

### 2026-12-02 (purchase register template) · Shai (with Claude)

- Branch `shai/register-template`: `docs/purchase-register-template.csv` (the `BOOK_COLUMNS` header plus `doc_type`;
  one fictional invoice and one credit note whose tax adds up). `docs/real-cases.md` points CAs to it.
- Checked: `test_the_purchase_register_template_reads_as_an_invoice_and_a_credit_note` in `tests/test_uploads.py`
  (header, 2 bills, INV then CRN, GSTIN checksum, cgst = sgst = taxable x rate / 200); it fails if a tax figure is off.
### 2026-12-02 (smoke test) · Shai (with Claude)

- Branch `shai/smoke-test`: new `src/gstagent/smoke.py`. `uv run python -m gstagent.smoke <address>` checks a deployed
  site: the home page is HTML, `/api/mode` says demo or real, the demo has cases, and in real mode a signed-out
  `/api/me` is refused (401). Prints OK or each problem; exits 1 on any. 60 s timeout for the sleeping free host.
- Checked: `tests/test_smoke.py` (13 tests, in-process, no network; pass with and without a built frontend), and
  once by hand against https://vouchsafe-demo.onrender.com: OK (it was asleep; about 60 s).
### 2026-12-02 (GSTR-2B upload messages) · Shai (with Claude)

- Branch `shai/upload-gstr2b`: `uploads.read_gstr2b` (built in #40) no longer puts Python's own error text in the
  message for a broken invoice, and a malformed supplier or invoice entry gets that message instead of a crash.
- New tests in `tests/test_uploads.py`: the portal's per-rate `items` shape is accepted, and four broken-invoice
  cases get the plain message (they fail on main's code, pass now). The rest of the task (not JSON, not GSTR-2B,
  wrong GSTIN or month, no invoices) was already built and tested in #40.
### 2026-12-02 (tests without .env) · Shai (with Claude)

- Branch `shai/tests-without-env`: `test_a_public_host_refuses_live_mode` sets placeholder Telegram settings, so
  the suite passes on a machine with no `.env`. Only the test changed, not `dashboard.py`.
- Checked: `env -i HOME=$HOME PATH=$PATH uv run pytest -q` with no `.env` (349 passed) and with a `.env` (349 passed).

### 2026-12-02 (Phase 3 live check) · Dakshan (with Claude)

- Live on a real phone (`--real --channel telegram --live`, sample client): the staff link linked the phone in one tap;
  the approved W1 question arrived as Kannada text plus a voice note in 8 s; the reply "ಇಲ್ಲ, ನಾವು ಎಂದಿಗೂ ಅದನ್ನು
  ಆದೇಶಿಸಿಲ್ಲ." came back to that case, was read as "never ordered", and the case moved to the CA hand-off; a server
  restart kept it. Fixed two labels that still said "simulated channel" / "only the demo chat" in product mode.
- Not checked: Lyzr (no key yet), a voice-note reply in product mode (this one was text).

### 2026-12-02 (Phase 3: real messaging) · Dakshan (with Claude)

- Branch `dakshan/real-messaging`. Each client has a **People** page: the goods receiver, the owner, the café helper
  and every supplier being chased, each with a one-time Telegram link (`t.me/<bot>?start=<token>`). Tapping it and
  pressing Start links that chat to that client and role (`accounts.py`: invites, links, sent messages).
- Approved messages go only to the linked chat, as text plus a voice note; to someone not linked, nothing is sent and
  the case says "share their link, then Try again". Replies come back to the case waiting on that person; a reply
  swiped onto a question goes to that question's case; with several waiting, the bot asks them to swipe. A
  supplier's message lands in their open case's history; strangers get "this chat isn't linked".
- `LLM_PROVIDER=lyzr` (Lyzr Agent Studio): text calls go to the Lyzr agent, JSON checked; bill photos go to Gemini;
  falls back to Gemini when Lyzr is busy. The number guard still checks every translation.
- Run: `--real --channel telegram` (needs only `TELEGRAM_BOT_TOKEN`). 349 tests, all offline (a fake bot and a
  fake Lyzr). In the browser: the People page lists the six people; without Telegram it says so.
- **Not checked live:** a real phone linking and replying, and a real Lyzr agent. Needs: the bot running in product
  mode (stop the demo's Telegram dashboard first: one bot can't be read by two servers), and a Lyzr key and agent id.
- **Next:** merge; then Phase 4 (go live).

### 2026-12-02 (Phase 2: client setup) · Dakshan (with Claude)

- Branch `dakshan/client-setup`. A CA adds a client (business name, GSTIN checked, GSTR-2B month, filing type, who
  receives goods and their language) and uploads two files: the GSTR-2B JSON from the portal and the purchase
  register CSV (`uploads.py`: plain errors naming the row; dates dd-mm-yyyy, dd/mm/yyyy or yyyy-mm-dd; amounts with
  commas; optional `doc_type` INV/CRN/DBN so credit notes match). Both in: the client's cases open from its own files,
  in its own name. Uploading again starts its cases over. The sample client's files can't be changed.
- Under the hood: `data.Shop` is one client's folder (`var/clients/<id>/`); the agent graph, case building, the
  simulated portal, bill photos, deadlines and the read-back all take a shop (the sample by default, so the demo is
  unchanged). A real client's "today" is the real date. 342 tests.
- Clicked through: add client, a wrong file (plain error), both uploads, open the cases (5 cases, the client's own
  name in the message to the supplier).
- Known limits: no supplier phone numbers yet for real clients (Phase 3 links each person's Telegram); IMS actions
  are still recorded on the simulated portal, labelled SIMULATED; the CA does them on the GST portal.
- **Next:** merge; then Phase 3 (real messaging).

### 2026-12-02 (Phase 1: accounts, server side) · Dakshan (with Claude)

- Branch `dakshan/spacing` (uncommitted Phase 1 work on top of the spacing commits). `--real` runs the product:
  `accounts.py` (users, scrypt passwords, 30-day session cookies, clients, 5 wrong tries per 15 min) and
  `workspaces.py` (sign-in API; `/api/w/<client>/...` goes to that client's own workspace, only for its CA). Each
  workspace is `make_app(mode="real")` with its own saved cases (`var/client-<id>.db`) and its own simulated portal
  (`make_portal()`). Demo-only actions (reset, a day passes, guard demo) answer 403 in real mode. 333 tests.
- Screens done the same day: landing page with sign-in / sign-up, client switcher with *Sample client*, sign-out;
  demo-only buttons hidden in real mode (approve reads *Approve (the owner agreed)*; typing a reply becomes *Record
  a reply* for one heard by phone). Clicked through: sign-up, sample client, approve, server restart (still signed
  in, case still waiting for the reply); demo mode unchanged.
- **Next:** merge, then Phase 2 (client setup) and Phase 3 (real messaging) can run side by side.
- Known limit: in real mode the simulated portal's state (IMS actions) is in memory; the cases themselves are saved.
  Phase 2 replaces the portal with the client's uploaded GSTR-2B.

### 2026-12-02 (UI polish) · Shai (with Claude)

- Branch `shai/ui-polish` on top of `dakshan/dashboard-structure`; only `frontend/src/` changed, one commit per fix.
  Labels 12 px minimum; selected case tinted with a blue bar; queue in two columns (Issue moved under the supplier,
  pills stacked), so all six cases fit at 1280×720; stat tiles readable (captions ≥ 4.5:1) with *Waiting on you*
  bigger; designed empty case panel; long drafts scroll in their box (print shows them in full); client names wrap;
  one focus ring for buttons, tabs and the bill-photo label; *Working…* pill while a request runs; slight press on
  buttons; tabular figures in tables.
- Checked: build clean; tests 322 passed, 1 failed only because this machine has no Telegram settings (passes with
  placeholder `TELEGRAM_BOT_TOKEN`/`TELEGRAM_DEMO_CHAT`); all 14 guide steps (with the photo upload: 2 of 7 resolved,
  the 7th is the uploaded Nandi case); 1440, 1280, 1100 px with no sideways scroll; W3 print layout previewed in the
  browser at A4 width. Not checked: printing on paper, a live (Telegram/Sarvam) run.
- **Next:** Dakshan reviews the draft PR. Left for later: one card padding and heading style everywhere, larger
  12 px helper text for the projector, quieter styling for secondary info, replacing `transition: all` in `index.css`.

### 2026-12-02 (dashboard structure) · Dakshan (with Claude)

- Branch `dakshan/dashboard-structure`, **not committed**. The dashboard now has an app header (logo, client
  name, offline/live badge, Demo guide button); the case queue sits above the bill upload and has a heading; the
  case panel has two tabs, *Overview* (what to do now, figures, the phone) and *Rules and audit trail*. Printing
  still prints both tabs. The demo guide opens the Overview tab itself if a button it points at is on a hidden tab.
- Checked: build clean, 323 tests, all 14 guide steps walked (2 of 6 resolved at the end, as before), the
  tab switch, 1440 and 1100 px. Not checked: printing on paper.
- No login page, on purpose: a CA phone-OTP login is a "production" line on the deck, not prototype work.
- **Next:** review the look, then commit, PR and merge (merging redeploys the public demo).

### 2026-12-01 (W2 side by side) · Dakshan (with Claude)

- Branch `dakshan/w2-side-by-side`. A W2 case where the supplier filed a different amount now shows **the shop's
  bill beside what the supplier filed** (invoice number, date, taxable value, GST), the differing cells marked
  "(differs)" as well as shaded, and one sentence saying what differs (the same words as the message to the
  supplier, now in `filed_diffs()`). The case stores the GST and invoice number exactly as filed in GSTR-2B
  (`filed_tax`, `filed_invoice_no`). 323 tests. Checked on Tumkur Steel Works at 1440 and 1100 px.
- Later the same day: DEMO.md has a Tumkur row in W2 (open the case, point at the two columns), and the demo
  guide has a matching step 9 of 14. Skip that row first if W1 runs long. Clicked through at 1440 px.
- **Demo guide (#34) merged and live.**

### 2026-12-01 (guided demo, night loop) · Claude for Dakshan

- Branch `dakshan/guided-demo` off `main` (local commit, not pushed). **Demo guide** button on the dashboard: a
  strip at the top walks `docs/DEMO.md` in 13 steps, opens the right case, highlights the real button to press (the
  presenter still clicks it) and shows a short line to say, with no figures in it. Next / Back / Esc. When it is
  open, the case panel sits below it. Walked all 13 steps, pressing each highlighted button, at 1440 and 1100 px.
  322 tests (frontend only, no new server code).
- **Your call:** the say-lines are my short versions of DEMO.md's; rewrite them in your own words if you'll read
  them out. The step list hard-codes the sample's case IDs, so on other data it only shows the lines.

### 2026-11-30 (hand-off) · Dakshan (with Claude)

- Docs checked for a teammate picking up tonight: milestone statuses brought up to date (timed Tamil rehearsal,
  Hindi text run, public demo), open tasks added to *Who does what* (two marked *open* for anyone), known gaps
  added (slow Telegram sends, print layout, demo sleep). AGENTS.md now says every merge to `main` redeploys the
  public demo. README layout lists the phone panel, `data/real_cases/` and the `Dockerfile`. All doc links resolve.
- **Where it stands:** `main` at the UI polish merge (#32), 322 tests, public demo current. Nothing in progress.
- **Next for a teammate:** the two *open* rows (W2 side-by-side diff; slow Telegram sends). Open a PR; Dakshan merges.

### 2026-11-30 (UI polish) · Dakshan (with Claude)

- The layout was plain and the phone moment was invisible to the room. Branch `dakshan/ui-polish`:
  - **Phone panel** on each case (`PhoneChat.jsx`), built from the case's outbox and audit trail.
  - **Layout:** case panel wider and sticky; client list hidden below 1280 px; queue text larger.
  - **Indian time:** audit-trail times and W3 "observed" dates were UTC (5½ hours early); now IST. 322 tests. Checked in the browser at 1440 and 1100 px.
- **Next (maybe):** a books-vs-portal side-by-side for W2 amount mismatches.

### 2026-11-30 (polish batch) · Dakshan (with Claude)

- Branch `dakshan/polish-batch`. 321 tests.
  - **Offline replies:** without the LLM, typed replies are read by the answer words the question offers
    ("arrived", "still coming", "never ordered", English) plus the scripted sentences; anything else is unclear.
  - **Late bill on the W1 case:** a matching photo adds "bill.received" to that case's history.
  - **Hand-off quotes every reply**, credited to who gave it (staff, then the café helper).
  - **Real-case loader** for the CA field test: `scenario.json` (period, today, staff name, workflows) +
    `books.csv` (purchase register) + the portal's GSTR-2B JSON; see `docs/real-cases.md`. `data/real_cases/` is
    git-ignored. The dashboard refuses real data on a public host or without `PAID_LLM=yes`.
  - `itc.gstr1a_flow@2` note: its date is when we fixed our reading, not a change in the law.
  - README links the public demo (Render free tier, Singapore; it sleeps when idle). PLAN wording: Dakshan leads
    the build.
- **Hindi live run** (`agent.demo --lang hi-IN --live`, Gemini): every Hindi and Telugu message kept its numbers
  (no fallback to English); the Hindi reply was read as never ordered.
- **Cost check:** about ₹13 per shop a month before portal access and hosting: AI ≈ ₹6 (Gemini 3.5 Flash-Lite list
  price $0.30/$2.50 per M tokens, ₹88/$; 40 bill photos, 8 messages, 1 read-back) and voice ≈ ₹7 (Sarvam ₹3 per
  1,000 characters, ₹0.49/min). Against ₹20 per client the margin is thin: decide the price before the deck.
- **Brief and business slides:** 6 slides (a private Claude artifact, link in Dakshan's chat): criteria and
  conditions mapped to demo moments, the JanAI Café path and jobs, price and cost, proof. Placeholders: the
  field-test row, the price decision. Layout not previewed.
- **Left:** CA ask; café path live on Telegram; Wi-Fi pull; print layout on paper; slow Telegram sends.

### 2026-11-30 (first-look features) · Dakshan (with Claude)

- Built the first-look features:
  - **Guard demo button** (`GET /api/cases/{id}/guard-test`): changes one amount in the waiting text and runs the
    real number check on a copy; the case is untouched.
  - **JanAI Café assisted path:** CA option "Send a JanAI Café helper to check" on W1 hand-offs (once per case);
    the helper's reply runs the same W1 steps; case marked "Assisted by JanAI Café".
  - **Deadlines** on W1/W2 cases from `gst.filing_calendar` and `itc.time_limit_16_4`.
  - **Payment tip** on open W2 cases: hold back the GST at risk until the supplier files (advice only).
  - **Evidence pack print / PDF** on W3 (browser print, no new dependency).
  - **Public demo:** `Dockerfile` (offline mode only; `--host` refuses `--live`/`--channel`).
- 311 tests. **Not done:** hosting the demo (needs an account you create: a Hugging Face Space is free); the print
  layout is unchecked on paper; the café path is not run live on Telegram.
- **Found:** the official FAQ says teams must be 4 enrolled students (no solo entries); confirm the HackCulture
  roster. `itc.gstr1a_flow@2` is dated from 30 Nov 2026 (our fix), but the rule has applied since 10 Jul 2024:
  don't present v1 → v2 as a change in the law.
### 2026-11-30 (consent) · Dakshan (with Claude)

- `docs/bill-consent-form.md` gains **Part 2: questions to your staff**, for the CA field comparison (up to 12
  mismatches, half asked the usual way, half by Vouchsafe on Telegram). It says what goes to Telegram, Sarvam and
  the paid AI (no GSTIN or PAN), that only the staff member's chat is messaged, and has the staff member's own
  signature. Either part can be signed alone. Docs only.
- **Before the test:** point `TELEGRAM_DEMO_CHAT` at the staff member's chat (and back after); run the paid key
  live once. Drafts of the CA and shop asks are in the chat, not sent.

### 2026-11-30 (rehearsal) · Dakshan (with Claude)

- **Timed rehearsal of CP/7781, Tamil, live Telegram and Sarvam voice: all four replies pass.** Branch
  `dakshan/rehearsal-w1`, docs only.

  | Run | Heard as | Reply → understood | End state |
  |---|---|---|---|
  | Never ordered (voice) | "நாங்க இந்த ஆர்டரை அனுப்பவே இல்லை" (said போடவே; still right) | 1 s | Hand-off → CA Keep Pending (SIMULATED), 4 s of clicks |
  | Arrived, no bill (voice) | word for word | 1 s | Bill-photo request on the phone 7 s after approve |
  | Still coming (voice) | word for word | 1 s | IMS Pending saved on approve |
  | Unclear ×2 (voice) | word for word | 1 s, 7 s | Asked again (sent in 7 s), then hand-off to the CA queue |
  | Late bill (photo) | read live in 2.7 s, `matched_case` CP/7781 | | Leaves the "no bill" list; joins the Chamundi cancelled-supplier line (3 → 4 bills), not the 31 matched |
  | Typed fallback (live) | Demo box | 1 s | CA Keep Pending in 9 s |
  | Offline restart | starts in seconds | | Only the scripted "never ordered" sentence is understood; "still coming" typed offline reads as unclear |

- **Question send times (approve → on the phone): 8, 50, 11, 47, 7, 7 s.** Sarvam speech is 2.6–4.3 s, so the
  slow ones are Telegram (text goes first, then the voice upload). Unfixed; on stage, start talking after approve.
- **Fixed:** the still-coming outcome now ends "(SIMULATED)" like the CA's IMS actions. 304 tests.
- **Gaps found:** the W1 case history doesn't record the late bill;
  the unclear hand-off quotes only the last reply; offline typed replies only cover "never ordered".
- **Not tested:** pulling the laptop's Wi-Fi mid-run (it would cut the agent driving the test); Hindi/Kannada.
- **Next:** decide on the slow sends; send the CA and shop asks for the field comparison.

### 2026-12-01 (scrub) · Dakshan (with Claude)

- Removed the event, problem-statement, venue and team names from every tracked file (docs, README, pyproject,
  one card note), so a public copy of the repo can't be found by searching for them. The card flag
  `verify_before_finale` is now `verify_before_release` (engine and all 15 cards). 304 tests pass.
- **Not changed:** git history (2 old commit messages still name the event) and the IPO SHERPA credit (needed for
  the original-work rule). The GitHub repo is private; keep it private until submission.

### 2026-12-01 (later) · Dakshan (with Claude)
- Rechecked everything merged since the split (#17–#25): code reread, demo flow driven end to end through the API,
  every read-back figure recomputed by hand from the data (all match). Found and fixed (branch
  `dakshan/readback-late-bill`): after the Chamundi photo, the read-back counted CP/7781 as a clean match *and*
  listed it as "no bill". Now counted once, with the cancelled supplier's exposed bills. Stale lines in DEMO.md
  and PLAN.md fixed. 304 tests.

### 2026-12-01 · Dakshan (with Claude)
- **Sachin has stepped back from day-to-day work; Dakshan leads the build from here.** All of Sachin's work is on `main` (PRs #18, #19,
  #21, #24; docs only, checked: no real data, keys or AI credit lines). His four tasks now name Dakshan.
- **Where his tasks stand:** consent form ready, no real bills collected; legal check done except the 28% rate,
  the TDS payment codes and the judgment text itself; native-check sheet and live texts ready, no readers yet; deck
  drafted with placeholders (problem numbers, the ask, real-bill accuracy).
- **Get from Sachin while he's reachable:** the deck (a claude.ai artifact in his account, not shared yet:
  https://claude.ai/artifact/JtpDhi73XtXFhheuAq8VtE). His ₹11-per-client cost figure is unchecked (Gemini price
  sheet, ₹88/$ rate).

### 2026-11-30 (night) · Dakshan (with Claude)
- Read-back as a voice note (branch `dakshan/voice-readback`): a button on the read-back card sends the shown text
  plus a Sarvam voice note in the owner's language to the demo chat. Live check of the voice part: Tamil read-back
  voiced in 5.8 s, 98 s long (demo script: play 5 s). Clicked through offline. 303 tests.
- **Not checked:** the real Telegram send from the button (same path as W1's voice note, which works); needs the phone.
- **Next:** timed run of the script in Hindi (with the phone).

### 2026-11-30 (night) · Sachin (with Claude)
- Draft prototype deck, 13 slides: https://claude.ai/artifact/JtpDhi73XtXFhheuAq8VtE (private until shared from
  its Share menu). Persona settled (see Known gaps). Cost to serve worked out: about ₹11 per client a month
  (Gemini 3.5 Flash-Lite bill reading ₹7.2, text ₹2.1, Sarvam voice ₹1.7; ~₹7.4 with batch reading), against
  ₹13–20 earned. Assumptions are on the slide.
- **Placeholders:** the problem slide's two numbers (from the v4 deck), the ask, the real-bill accuracy result.
- **Not checked:** how the slides render (no preview here); Gemini's official rate sheet; the ₹88/$ rate.
- **Next:** team fills the placeholders; Dakshan's `docs/DEMO.md` line "[the ask from the deck]" follows the ask.

### 2026-11-30 (evening) · Dakshan (with Claude)
- Merged Sachin's #21 (native-speaker check sheet). Unblocked it: `docs/native-check-texts.md` has messages A, B
  and C translated live into Hindi, Kannada and Tamil (gemini-3.5-flash-lite), all with the same numbers.
- **Next:** Sachin: one reader per language fills in the findings table in `docs/native-check.md`.

### 2026-11-30 (later) · Dakshan (with Claude)
- Reviewed and merged Sachin's PRs #18 (consent form) and #19 (legal check), after merging `main` into each.
- From his legal check: `itc.gstr1a_flow@2` (branch `dakshan/gstr1a-v2`): the cut-off is the supplier's GSTR-1
  due date (11th, 13th for quarterly), not the 14th. The demo is unaffected (its GSTR-1A is filed 18 Nov, same
  answer either way). 301 tests. Label template now asks for the form number, as the consent form says.
- **Left from the legal check:** 28% in `gst.rate_check` (confirm the CBIC notification first); TDS payment codes
  in `tds.contractor` (check on the income-tax portal); the *Shaurya Alloys* judgment itself (phhc.gov.in, by hand).
- **Before real bills are read:** a paid AI key (Gemini with billing, or Claude). We only have a free Gemini key.

### 2026-11-30 · Dakshan (with Claude)
- **Live rehearsal of `docs/DEMO.md`, all steps passed** (`--lang ta-IN --channel telegram`), no errors, no manual
  steps: bill photo (Nandi, read by gemini-3.5-flash-lite, new W2 case with a Kannada message) → W1 "never ordered"
  by voice in Tamil (sent in 8 s, transcribed word for word, understood in 19 s by Groq) → CA Keep Pending → W2
  closed after a day → W3 proof requested → read-back in Tamil, numbers intact, owner confirmed. Not timed end to end.
- **Found:** start-up took ~75 s and the photo read was slow: Gemini was busy and each call waits out the full
  timeout on every busy model (6 s for text, 120 s for a photo) before Groq or flash-lite answers. Long GSTINs
  spill out of the narrow side-by-side message boxes. The hand-off shows "(read as: never_ordered)". The read-back
  says "your CA decides" for W3 after the CA already asked for proof.
- **Fixed after the run** (same branch): busy Gemini models skipped for 5 minutes (start-up 75 s → 17 s, photo
  read 3.3 s, both live); the Telegram listener retries a failed first call; read-back wording from the real
  outcome; plain words in the hand-off; GSTINs wrap. 297 tests.
- **Next:** a timed run of the whole script, then Hindi and Kannada.

### 2026-11-29 (very late) · Sachin (with Claude)
- Native-speaker check started (branch `sachin/native-check`): `docs/native-check.md` lists the messages that go
  out in Hindi, Kannada or Tamil (W1 question, read-back, a W2 supplier message, the scripted reply), what to look
  for, and a findings table. English texts taken from an offline demo run.
- **Blocked on:** the live translations (need an AI key). Dakshan: please share texts or screenshots from your next
  live run in hi, kn and ta.
- **Next:** Sachin: find one reader per language; the scripted replies (part D) can be checked now.

### 2026-11-29 (late night) · Sachin (with Claude)
- Legal check started (branch `sachin/legal-check`): `docs/legal-check.md`. No card files changed.
- **For Dakshan:** `itc.gstr1a_flow` uses the 14th as cut-off; the rule's cut-off is the GSTR-1 due date (11th/13th).
  `gst.rate_check` keeps 28%, but tobacco moved to 40% from 01-02-2026. `tds.contractor` payment codes disagree
  between sources (1023/1024 vs 1017).
- **Not verified:** *Shaurya Alloys* paras 103(iv)/(vi) checked against commentary only (they agree with the card);
  rows marked "Not re-read" need the official text opened.
- **Next:** Sachin: download the judgment from phhc.gov.in and check para 103 word for word.

### 2026-11-29 (night) · Sachin (with Claude)
- Consent form for real bills (branch `sachin/real-bills`): `docs/bill-consent-form.md`. Print one per shop; only
  the overall score goes public; paid AI only (owner ticks Claude or Gemini); deleted by 31 Jan 2027. Signed forms
  stay offline; the labels file's `consent_from` column takes the form number, not the owner's name.
- **To check:** that the paid Claude/Gemini terms really exclude training, and that we have a paid key for each.
- **Next:** Sachin: first 8–10 bills from 2–3 shops, labelled in `data/real_bills/labels.csv`.

### 2026-11-29 (night) · Dakshan (with Claude)
- Owner's read-back before filing (branch `dakshan/read-back`): `readback.py` + a dashboard card; demo script
  step 4:00 uses it. Checked live: Tamil and Hindi, numbers carried both ways (~14 s each: the two faster Gemini
  models were busy and timed out first). Clicked through offline in the browser. 294 tests.
- **Not done:** sending the read-back to the owner's phone as a voice note; it's only on the dashboard.
- **Next:** the live rehearsal with the phone (now includes the read-back).

### 2026-11-29 (evening) · Dakshan (with Claude)
- Work split with Sachin from today: table "Who does what" at the top. Sachin starts on real bills (template
  `docs/bill-labels-template.csv`, files in git-ignored `data/real_bills/`) and the *Shaurya Alloys* copy.
- **Next:** Dakshan: live rehearsal with the phone. Sachin: read AGENTS.md, then the first bills.

### 2026-11-29 (later) · Dakshan (with Claude)
- Bill photo upload on the dashboard (branch `dakshan/photo-upload`): photo → read → validators → matcher, then a
  new W2 case if the supplier hasn't reported it. Checked offline in the browser with the Nandi and Chamundi
  samples; 291 tests. `docs/DEMO.md` now shows the photo on the dashboard.
- Live read checked through the endpoint: Nandi photo read in 5.8 s (gemini-3.5-flash-lite), W2 case opened.
  **Not checked:** a live read clicked through the page itself, and photos other than the samples.
- **Next:** rehearse the script with the phone ("never ordered" by voice), then record the video.

### 2026-11-29 · Dakshan (with Claude)
- Demo script drafted (branch `dakshan/demo-script`): `docs/DEMO.md`, 5 minutes, built from what the dashboard
  shows today (each step driven through the API to get the real texts and buttons). Setup checklist, what to do
  when something breaks, likely questions.
- **Not rehearsed:** "never ordered" by voice (the script's W1 answer) has not been run live; nor the whole 5
  minutes. The ask and the cost numbers in the opening still come from the deck.
- **Next:** one full timed run of the script with the phone; then record the video.

### 2026-11-28 (late night) · Dakshan (with Claude)
- 40-bill accuracy test (branch `dakshan/accuracy-40`): `python -m gstagent.accuracy` renders 40 fictional bills with
  known answers (half with day <= 12, `-`/`/`/`.` dates, dim, tilted, blurred) and scores each field. Live run:
  **600/600 fields, 40/40 bills right**, nothing slipped through, all answered by gemini-3.5-flash-lite. 289 tests.
- **What it does not show:** these are clean computer-printed bills. Real bills (thermal, handwritten, creased,
  phone-shot at an angle) will score lower; the spec's figure must come from 20–40 consented real bills.
- **Next:** collect real bills with written consent, label them, score them the same way.

### 2026-11-28 (night) · Dakshan (with Claude)
- **Live rehearsal, 3 runs, all passed** (`--lang ta-IN --channel telegram`, Tamil voice replies from the phone):
  1. "வரவில்லை" → still coming → IMS Pending approved. 5m19s.
  2. "வந்துவிட்டது" → arrived → bill photo requested. 2m07s.
  3. "தெரியல" twice → unclear twice → hand-off → CA Keep Pending (the stage path). 5m43s.
  Each send took 4–7 s; each reply was understood in 2–10 s. No errors, no manual steps. LLM: Gemini set as
  primary; which model answered is not recorded.
- **Found:** start-up and Reset each take ~40 s (all 6 drafts translated live, one by one) and the page sits
  blank meanwhile, showing "Messages are simulated" until data loads; Reset was hit 6 extra times by mistake.
  Run 3's extra time was looking for Keep Pending: it appears only after the owner approves the hand-off.
- **Fixed after the runs** (branch `dakshan/rehearsal-fixes`): Reset reuses translations (now under 1 s; start-up
  ~6 s); the banner says "Loading…" until data arrives; it shows the model that last answered (it was
  `gemini-3.5-flash-lite`: the two faster models were busy, which is why start-up was slow); Reset asks first;
  the hand-off button reads "Send to the CA (owner approves)" and says the CA picks next. 287 tests.
- **Next:** the 40-bill labelled accuracy test; Hindi and Kannada live runs.

### 2026-11-28 (evening) · Dakshan (with Claude)
- PR #9 (dashboard) merged after main was merged into it; main has 283 tests.
- `itc.evidence_pack` v2 (branch `dakshan/evidence-pack-v2`): list per *Shaurya Alloys* para 103(vi); toll and bank
  proof are "also worth having"; no "X of 7" score. 286 tests.
- **Unverified:** the para 103(vi) wording comes from commentary, not the judgment itself; get the certified copy
  (P&H HC site) before the final demo. **Next:** live Telegram rehearsal (needs the phone), 3 runs.

### 2026-11-28 (later) · Dakshan (with Claude)
- Date check (branch `dakshan/date-check`): bills now carry the date as printed; read day first, it must agree with
  the model's date, or the shop is asked to confirm before a supplier is chased. Catches the Groq 1 Oct / 10 Jan
  misread. 244 tests on this branch.
- **Not covered:** a model that copies the printed date wrong too; a bill really printed month first. In the
  40-bill test, count wrong dates that passed this check separately.
- **Merge note:** merged into PR #9 (dashboard) on 28 Nov; test counts updated there.

### 2026-11-28 · Dakshan (with Claude)
- CA dashboard built (branch `dakshan/ca-dashboard`, plan in `docs/superpowers/plans/`): every hand-off now waits
  for the CA's decision, with IMS buttons only when an IMS record exists (W2 bills missing from 2B get Wait /
  Follow up / Close); W3 evidence says when the portal was observed instead of "at purchase"; FastAPI
  `dashboard.py` + React page. 283 tests with the date check merged in. Stage path checked offline in the browser.
- Decisions behind it (cross-check of Gemini, Claude and ChatGPT reviews): `docs/PROGRESS-LOG.md` section 5b.
- **Unverified:** live run with `--channel telegram` (needs the phone). **Next:** rehearse the stage path live 3
  times and log time, LLM used and manual steps; then the 40-bill labelled accuracy test.

### 2026-11-27 (night) · Dakshan (with Claude)
- Slow drafting fixed (branch `dakshan/fast-drafts`): when `gemini-3.8-flash` is busy, `gemini-3.6-flash` took
  18–32 s on short text; text-only calls now time out after 6 s and move on (`flash-lite` answers in ~1 s).
  Translation now ~7.5 s at worst under load. 228 tests.
- **Next:** run the live W1 in a few more languages; native-speaker check of the translations.

### 2026-11-27 (evening) · Dakshan (with Claude)
- Meta WhatsApp is locked until business verification (see Known gaps); inbound works, outbound fails (131031).
- Sarvam tested live: TTS returns Ogg/Opus (WhatsApp/Telegram voice-note format); STT read the Hindi clip back word for word.
- Decision: Telegram bot for the live demo (free, no expiry, real voice notes, no tunnel). Branch
  `dakshan/telegram`: `channels/telegram.py`, `live.py --channel telegram|whatsapp` (default telegram). 227 tests.
- **Live run (Tamil):** question went out as text plus voice note; the Tamil voice reply was transcribed word for
  word, read as `never_ordered`, and the case was handed to the CA. Drafting once took ~1 min (Hindi run; Gemini busy).
- **Not verified:** other languages live; answer buttons not built (replies are typed or spoken).
- **Next:** run the live W1 in a few more languages.
  Setup for a new machine: bot from @BotFather → `TELEGRAM_BOT_TOKEN`, send /start,
  `python -m gstagent.channels.telegram` → `TELEGRAM_DEMO_CHAT`, then `python -m gstagent.channels.live --lang ta-IN`.

### 2026-11-27 (afternoon) · Dakshan (with Claude)
- Branch `dakshan/channels`: `channels/whatsapp.py` (Cloud API v27.0: text, voice note, signed webhook, media
  download), `channels/voice.py` (Sarvam `bulbul:v3` TTS as Ogg/Opus, `saaras:v4` STT), `Agent(deliver=...)`,
  and `channels/live.py` (W1 on real WhatsApp, owner approves in the terminal). Every message goes only to
  `WHATSAPP_DEMO_TO`. 10 offline tests, 221 in total.
- **Not verified:** nothing has run live (no Meta app, Sarvam key or tunnel yet). Unsure: whether Sarvam's
  `opus` output plays as a WhatsApp voice note (needs Ogg/Opus); if not, switch to mp3 (plays as plain audio).
- **Next:** make a Meta developer app (test number, add your phone), a Sarvam key, install `cloudflared`, then
  run `python -m gstagent.channels.live --lang hi-IN` and reply by voice. Costs: WhatsApp ₹0, Sarvam about ₹0–150.

### 2026-11-27 (late morning) · Dakshan (with Claude)
- Branch `dakshan/live-fixtures`: the 3 bill fixtures are now live Gemini recordings (all read right, ~5.5 s
  each, Groq fallback off for the run). README marks P0 done. 211 tests pass.
- **Next:** start the 7 Dec channels (WhatsApp + Sarvam voice); check their costs first.

### 2026-11-27 · Dakshan (with Claude)
- Live Groq check (`qwen/qwen3.8-27b`, 4–6.5 s per bill): Nandi read right; Chamundi's date read as 10 Jan
  instead of 1 Oct (a false mismatch; now caught by the date check, 28 Nov); Kaveri's amounts came back as junk, so the validator asked for a re-snap.
  Nothing unsafe got through, but Groq reads bills worse than Gemini (3/3): keep Gemini first, Groq as backup.
- **Not verified:** Groq on text (replies, translation).
- Branch `dakshan/mismatch-reason`: the CA-queue reason and the supplier message now name only the field that
  differs (taxable value, date or both), so a date-only mismatch no longer reads "₹62,000 but the bill says
  ₹62,000". 211 tests pass.

### 2026-11-26 (night) · Dakshan (with Claude)
- Branch `dakshan/groq-fallback`: a busy or rate-limited Gemini now falls back to Groq when `GROQ_API_KEY` is
  set. 209 tests pass. **Not verified:** a live Groq call (no Groq key yet).
- **Next:** add a free Groq key to `.env` and read the 3 fixture bills with `LLM_PROVIDER=groq` once.

### 2026-11-26 (evening) · Dakshan (with Claude)
- Merged the agent loop into `main` (PR #1).
- Branch `dakshan/llm-switch`: `llm.py` now picks the LLM from `LLM_PROVIDER` (gemini default, groq, claude),
  keys from a git-ignored `.env` (`.env.example`). 204 tests pass.
- Live check on Gemini free tier: 3 fixture bills read right; `--live` demo in Hindi, Tamil, Telugu ran end to end.
  Found and fixed: translations in the wrong script (Tamil came back in Kannada script). Busy models fall back.
- **Not verified:** Groq and Claude live; native-speaker check of the translations; the free tier is often busy
  (503), so rehearse the demo early and keep `--replay` fixtures as backup.
- **Next:** replace the 3 hand-made `.reply.json` fixtures with the live recordings; start the 7 Dec channels.

### 2026-11-26 (later) · Dakshan (with Claude)
- Built the agent loop on branch `dakshan/agent-loop`: `agent/` (LangGraph + SQLite), W1/W2/W3, hash-bound owner
  approvals, audit log, `llm.py`, `snapshots.py`, mock-portal cancellation event.
- Made it multilingual (was Kannada-only): `language.py` (11 languages, GSTIN/PAN masking, translation),
  per-recipient message language, replies in any language, suppliers in the data now use 7 languages. 195 tests pass.
- `uv run python -m gstagent.agent.demo` runs all three workflows end to end offline.
- **Not verified:** Claude translating and reading replies live (stubbed in tests and the offline demo).
- **Next:** open a pull request for the branch; then the 7 Dec channels milestone (WhatsApp + Sarvam) plugs into
  the `send` node and the `reply` pause in `agent/graph.py`.

### 2026-11-26 · Dakshan (with Claude)
- Built the P0 pipeline: `extract.py`, `validate.py`, `ca_queue.py`, rule card `gst.tax_split@1`, three fixture bills
  in `tests/fixtures/bills/`. 163 tests pass.
- Moved the spec into `docs/SPEC.md`; added `AGENTS.md`, `PLAN.md`, `CHANGELOG.md` and a `CLAUDE.md` that loads AGENTS.md.
- **Not verified:** the live Claude call (no API key on this machine). The fixture replies are hand-made, not recorded.
- **Next:** run the live check in *P0: left to finish*, then claim a milestone above and start the agent loop.
