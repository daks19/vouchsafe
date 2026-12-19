<div align="center">

<img src="frontend/public/logo.png" width="96" alt="Vouchsafe logo" />

# Vouchsafe

### The GST close for India's micro businesses — from a shop's bill photos to a CA‑ready pack.

*It reads the bills, finds what the GST portal disagrees with, asks the right person in their own language,
and **stops at the line where a professional files.***

<br/>

[![Live demo](https://img.shields.io/badge/▶_Live_demo-vouchsafe--demo.onrender.com-1f3d2b?style=for-the-badge)](https://vouchsafe-demo.onrender.com)

![Python](https://img.shields.io/badge/Python-3.12-1f3d2b?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-1f3d2b?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agent-1f3d2b)
![React](https://img.shields.io/badge/React_19-Vite_+_Tailwind_4-1f3d2b?logo=react&logoColor=white)
![Languages](https://img.shields.io/badge/languages-11_Indian-1f3d2b)
![Tests](https://img.shields.io/badge/tests-pytest-1f3d2b?logo=pytest&logoColor=white)

<sub>The demo is a sample practice of 15 fictional clients with a simulated GST portal. It sleeps when idle — the first visit can take up to a minute.</sub>

</div>

<br/>

<p align="center">
  <img src="docs/screenshots/landing.png" alt="Vouchsafe landing page: one bill followed through the gap between the shop's books and the GST portal" width="100%" />
</p>

## Why it exists

A kirana, a hardware shop, a rice mill: each one's input tax credit depends on **its suppliers** filing correctly.
When a supplier forgets, keys the wrong amount, or has its registration cancelled from a past date, the shop loses
credit it already paid for — and usually finds out months later, from a notice.

The Chartered Accountant who files for forty such shops cannot chase every supplier, translate every question, or
re-check every bill by hand. **Vouchsafe does the chasing, the asking and the checking — and leaves every decision and
every filing to the CA.**

<table>
<tr>
<td width="33%" valign="top">

#### 🧾 Reads every bill
Bill photos → an LLM's vision reads fixed fields with a confidence each → Python validators check the GSTIN
checksum, the tax split and the arithmetic. An e‑invoice QR is read without AI and overrides the model.

</td>
<td width="33%" valign="top">

#### 🔎 Matches against GSTR‑2B
A four‑tier matcher plus effective‑dated **rule cards** compare the shop's books with what the portal holds.
Each mismatch becomes a **case**, ranked by the money at stake.

</td>
<td width="33%" valign="top">

#### 🗣️ Asks in their language
A LangGraph agent messages the owner or the supplier in any of **11 Indian languages**, by text or voice
(Telegram + Sarvam), and waits for a human approval before anything goes out.

</td>
</tr>
</table>

## How it works

```mermaid
flowchart TB
    subgraph IN["📥 What the CA uploads"]
        direction LR
        A["Bill photos"]
        B["Purchase register<br/>(CSV)"]
        C["GSTR‑2B<br/>(JSON)"]
    end

    subgraph CORE["⚙️ Deterministic core"]
        direction LR
        D["Vision read<br/><i>extract.py</i>"]
        E["Validators<br/><i>validate.py · gstin.py</i>"]
        F["Matcher<br/><i>matcher.py</i>"]
        G["Rule cards<br/><i>rules/cards/*.yaml</i>"]
    end

    subgraph AGENT["🤖 Agent (LangGraph)"]
        direction LR
        H["Case per mismatch<br/>W1 · W2 · W3 · W4"]
        I{"Human<br/>approval"}
        J["Message in the<br/>person's language"]
    end

    subgraph OUT["📤 For the CA"]
        direction LR
        K["Dashboard<br/>queue · evidence · audit"]
        L["GSTR‑3B Table 4 draft<br/>e‑way bill draft"]
    end

    A --> D --> E --> F
    B --> F
    C --> F
    G -. "every figure" .-> F
    F --> H --> I
    I -- "approved, exact text" --> J --> H
    H --> K --> L
    L -. "a person files" .-> M(["🏛️ GST portal"])

    style I fill:#1f3d2b,color:#fff
    style M fill:#f4f1ea,stroke:#1f3d2b,stroke-dasharray: 4 4
```

### The four workflows

| | When | What the agent does | Hands to the CA when |
|---|---|---|---|
| **W1** | A bill is on the GST portal but **not in the shop's books** | Asks the shop, in its own language, whether it arrived | The reply is unclear twice — it never guesses |
| **W2** | A bill is in the books but **the supplier hasn't reported it** | Chases the supplier for a GSTR‑1A correction, re‑checks the portal | The portal still disagrees after three checks |
| **W3** | A supplier's **registration was cancelled from a past date** | Builds an evidence pack: what proof exists, what is missing | Always — the CA decides |
| **W4** | A supplier issues a **credit note** | Prepares the IMS choice with the credit to reduce, per tax head | Always — the CA decides in IMS |

### The approval gate

Nothing leaves Vouchsafe without a person approving **the exact text** that will be sent. Change one word or one
rupee, and the approval no longer counts.

```mermaid
sequenceDiagram
    autonumber
    participant M as Matcher + rule cards
    participant A as Agent
    participant G as Number guard
    participant CA as CA / owner
    participant P as Shop or supplier

    M->>A: Mismatch → open a case
    A->>A: Draft the question (LLM translates, never computes)
    A->>G: Every figure in the draft
    G-->>A: Only figures the case computed pass
    A->>CA: Show the exact text, hash‑bound
    CA-->>A: Approve
    A->>P: Send (Telegram · voice · simulated outbox)
    P-->>A: Reply, read back into a fixed answer
    A->>CA: Recommendation on the dashboard
    Note over CA: The CA decides. A person files.
```

## A look inside

<table>
<tr>
<td width="50%">
<img src="docs/screenshots/cases.png" alt="Cases page: open cases ranked by GST at stake, with one case open showing the question waiting for approval" />
<p align="center"><b>Cases</b> — ranked by GST at stake, each one with the next step and who it's waiting on.</p>
</td>
<td width="50%">
<img src="docs/screenshots/owner.png" alt="Owner view in Tamil: the message to the shop owner, with Send and Don't send buttons" />
<p align="center"><b>Owner view</b> — the shop owner reads and approves in their own language (here, Tamil).</p>
</td>
</tr>
<tr>
<td colspan="2">
<img src="docs/screenshots/return-pack.png" alt="Return pack: GST ready to claim, held back amounts, and a flow of where the month's GST goes" />
<p align="center"><b>Return pack</b> — where the month's GST goes: ready to claim, held back, and why.</p>
</td>
</tr>
</table>

## Design rules

> [!IMPORTANT]
> 1. **The LLM never computes.** Every figure comes from a rule card; `guard.check()` blocks anything else.
> 2. **Profile gate first.** Monthly, QRMP or composition; individual or firm; prior‑year turnover. A rule that does
>    not apply stays silent (e.g. no contractor TDS for a proprietor below ₹1 crore).
> 3. **Rules are effective‑dated and tested.** A card version carries its window, citations and worked examples;
>    `pytest` runs every example.
> 4. **Prepare, never file.** The ceiling is "ready for CA filing". Every outward action waits for human approval.
> 5. **Label every simulation.** Mock endpoints return `X-Simulated: true` and a `_simulated` banner.

## Tech stack

| Layer | Built with |
|---|---|
| Agent | LangGraph (one thread per case, SQLite checkpoints, hash‑bound approval pauses, append‑only audit chain) |
| Backend | Python 3.12 · FastAPI · Pydantic · `Decimal` for all money · `uv` |
| Bill reading | Gemini (default) or Claude vision · `zxing-cpp` for e‑invoice QR codes |
| Rules | YAML rule cards with citations, effective windows and worked examples |
| Channels | Telegram bot · WhatsApp Cloud API adapter · Sarvam speech‑to‑text / text‑to‑speech |
| Frontend | React 19 · Vite · Tailwind CSS 4 · Recharts · lucide icons |
| Deploy | Docker · Caddy · Render (public demo) |

## Check the claims yourself

Each claim below names the test that proves it (`uv run pytest <id>`). What is real and what is simulated is
[further down](#what-is-real-simulated-or-done-by-hand).

| Claim | Test |
|---|---|
| A figure the case did not compute is blocked | `tests/test_guard.py::test_blocks_invented_number`, `tests/test_stress.py::test_number_changed_is_blocked` |
| An approval counts only for the exact text shown | `tests/test_stress.py::test_text_changed_is_refused_and_case_still_waits` |
| Every outward action comes right after an owner's approval | `tests/test_agent.py::test_every_outward_action_comes_right_after_an_owner_approval` |
| An unclear reply is asked again, then goes to the CA; the agent never guesses | `tests/test_agent.py::test_w1_unclear_twice_goes_to_the_ca` |
| Ask answers from computed figures, and refuses to file, pay or send | `tests/test_assistant.py::test_every_answer_passes_the_number_guard`, `tests/test_assistant.py::test_it_refuses_to_file_pay_or_send` |
| A supplier's credit note is its own case, not a missing bill | `tests/test_w4.py::test_credit_note_opens_w4_not_w1` |
| Every rule card runs its worked examples | `tests/test_rules.py::test_card_examples` |
| The audit history shows an edit | `tests/test_data_pages.py::test_audit_chain_notices_an_edit_and_conversations_record_sends` |
| The cash line is the held-back GST, worded with its assumption | `tests/test_cash_line.py::test_the_line_names_the_figure_and_its_assumption` |
| Live AI falls back to the recorded path when the AI is busy, and says so | `tests/test_live_ai.py::test_an_ai_error_falls_back_to_the_recorded_reading` |
| The scripted demo replies never spend the AI | `tests/test_live_ai.py::test_scripted_reply_is_read_by_the_recorded_rules_and_spends_nothing` |
| Live AI has a daily budget | `tests/test_live_ai.py::test_client_cap_then_daily_cap` |
| Cases are ordered by money at stake, and say why | `tests/test_priority.py::test_reason_names_the_stake_and_the_return` |
| A hidden instruction in a reply is never carried out | `tests/test_stress.py::test_hidden_instruction_is_read_as_a_fixed_answer_and_never_reaches_a_draft` |
| Matching finds every planted answer in the sample data | `tests/test_evidence.py::test_the_sample_shop_finds_every_planted_answer` |
| A return's three-year limit is worked out from its due date | `tests/test_rules.py::test_card_examples` (card `gst.time_bar`), `tests/test_deadlines_closing.py::test_a_monthly_shop_has_six_in_order` |
| The owner's note is recorded in every language with the same figures | `tests/test_owner.py::test_the_morning_note_is_recorded_in_every_language` |
| Rent to an unregistered landlord: reverse charge, and the composition exclusion from 16-01-2025 | `tests/test_rules.py::test_card_examples` (card `gst.rcm_rent`), `tests/test_rcm.py::test_rent_from_an_unregistered_landlord_gives_the_tax_and_a_self_invoice` |
| A section 17(5) category is flagged for the CA, never removed | `tests/test_bill_checks.py::test_a_caterers_bill_is_flagged_for_section_17_5_and_the_credit_is_not_removed` |
| A notice's heads are checked against its printed total | `tests/test_notice.py::test_heads_that_do_not_add_up_are_said_with_both_figures` |
| Every supplier's GSTIN checked in one go, labelled simulated | `tests/test_dashboard.py::test_every_supplier_gstin_is_checked_once_and_recorded` |
| Undoing a staged IMS choice is an audit event and the chain still verifies | `tests/test_dashboard.py::test_a_staged_ims_choice_can_be_undone_and_each_step_is_in_the_audit_trail` |
| MSME pay-by dates follow s.15: 45 days at most, 15 with no agreement, traders excluded | `tests/test_rules.py::test_card_examples` (card `msme.payment_due`), `tests/test_msme.py` |

**Known gaps, said plainly:** bill-reading accuracy is measured on fictional photos, not on real shops' bills; the
GST portal and filing are simulated; WhatsApp waits for Meta's business verification (Telegram is live); the field
run with a CA has not happened yet; live AI on the public demo uses a free tier, so it can be busy (the demo then
answers from recorded readings and says so).


## Run it locally

Needs Python 3.12 with [uv](https://docs.astral.sh/uv/), and Node 20+ for the dashboard.


```bash
uv sync
uv run pytest -q                                    # rule cards, matcher, guard, mock portal, bill pipeline, agent, languages, channels, dashboard
uv run python -m gstagent.demo                      # reconciliation + rule checks on the synthetic trader
uv run python -m gstagent.synth.generate            # regenerate data/synthetic (deterministic, --seed 7)
uv run uvicorn gstagent.mock_gstn.app:app --port 8100   # simulated GST portal; docs at /docs

# Bill photo -> CA-queue exception. --replay uses a saved Claude reply (offline, no key needed).
uv run python -m gstagent.ca_queue tests/fixtures/bills/nandi_missing_in_2b.png \
    --replay tests/fixtures/bills/nandi_missing_in_2b.reply.json
# Live: cp .env.example .env, add a key (Gemini's is free), drop --replay (--save-reply out.json keeps the reply)
uv run uvicorn gstagent.ca_queue:app --port 8200        # POST raw image bytes to /ca-queue/bills; GET /ca-queue
uv run python -m gstagent.synth.bill_images             # re-render the fixture bill photos (dev group: Pillow)

# Agent loop: W1 to W4 end to end on the in-process mock portal, approving every pause; prints each audit log.
uv run python -m gstagent.agent.demo --lang hi-IN       # shop speaks Hindi; any of the 11 codes in language.py
# add --live so the LLM translates each message into the recipient's language and reads the reply

# W1 on a real Telegram bot + Sarvam voice (keys in .env; see src/gstagent/channels/telegram.py and live.py)
uv run python -m gstagent.channels.live --lang ta-IN          # --channel whatsapp once Meta verifies the business

# CA dashboard: one page over the live agent. Build the page once (Node 20+), then open http://localhost:8000
(cd frontend && npm install && npm run build)
uv run python -m gstagent.dashboard                             # rehearsal: offline, no keys, simulated channel
uv run python -m gstagent.dashboard --lang ta-IN --channel telegram   # W1 to the Telegram demo chat (live LLM + voice)
uv run python -m gstagent.dashboard --real                      # product at localhost:8001: CAs sign in to their clients (data in var/)
uv run python -m gstagent.dashboard --real --channel telegram   # + each person's own Telegram (People page links)
uv run python -m gstagent.supa                                      # accounts in Supabase (3 values in .env): makes the demo login
# On the page, "Add a bill photo" reads, checks and matches a photo; a bill the supplier hasn't reported opens a W2 case.
# Offline it reads only the three sample photos (their recorded replies); live it reads any photo.

# Public demo (offline only: sample data, simulated portal and channel, no keys). Any Docker host, e.g. a
# Hugging Face Space (Docker, port 7860). The dashboard refuses --live or --channel on a public host.
docker build -t vouchsafe-demo . && docker run -p 7860:7860 vouchsafe-demo
```

Fixture bills (`tests/fixtures/bills/`): `nandi_missing_in_2b` (supplier hasn't reported it → ITC at risk),
`chamundi_matches_2b` (matches the 2B-only record → nothing to review), `kaveri_wrong_split` (IGST inside one
state → re-snap). Their `.reply.json` files are recorded model answers (updated 10 Dec to add item rows), replayed offline in tests.


<details>
<summary><b>📁 Code layout</b></summary>


| Path | What it is |
|---|---|
| `src/gstagent/models.py` | Case schema: the single source of truth (profile, bills, portal records, matches, tasks, approvals, timeline). Money is `Decimal`. |
| `src/gstagent/gstin.py` | GSTIN structure + Luhn mod-36 checksum. OCR 'Z' repair only when the checksum then passes; never rewrites valid `D`/`C` (TDS/TCS) GSTINs. |
| `src/gstagent/rules/` | Effective-dated **rule cards** (`cards/<id>@<version>.yaml`) plus their logic (`logic.py`). |
| `src/gstagent/extract.py` | Claude vision reads a bill photo into fixed fields, each with a confidence; unclear = null. Only the image is sent; the prompt has no GSTIN/PAN. |
| `src/gstagent/einvoice.py` | Reads an e-invoice's QR code from the photo (no AI) and checks the AI's read against it: blanks are filled, a disagreement stops the bill. Signature not verified yet. |
| `src/gstagent/validate.py` | Checks on what Claude read: required fields + confidence, GSTIN check digit, CGST/SGST vs IGST split (`gst.tax_split`), arithmetic. A failure is a "resnap" task. |
| `src/gstagent/ca_queue.py` | Photo → extract → validate → matcher + rule cards → CA queue rows. CLI and FastAPI app. |
| `src/gstagent/agent/` | LangGraph agent: one thread per case (`cases.py`), W1–W4 graph (W4: a supplier's credit note, decided by the CA in IMS with the credit to reduce per tax head) with hash-bound approval pauses and an append-only audit log (`graph.py`), Claude reading the shop's reply (`reply.py`), scripted demo (`demo.py`). SQLite checkpointer keeps cases across restarts. |
| `src/gstagent/uploads.py` | Checks a client's uploaded GSTR-2B JSON (that month's, or a later one) and purchase register CSV (one bill per invoice, even when listed per rate); plain errors that name the row. |
| `src/gstagent/accounts.py`, `workspaces.py` | Real mode: CA accounts (scrypt passwords, session cookies), each CA's clients, and one saved workspace per client behind `/api/w/<client>/`. |
| `src/gstagent/dashboard.py` | CA workspace API: lists cases with status and readiness, owner approvals and CA decisions (hash-bound), typed or Telegram replies, demo controls; serves `frontend/dist`. |
| `frontend/` | React 19 + Vite + Tailwind 4 page: client list, readiness meter, exception queue, case detail with approvals, CA decision, the conversation as a phone (`PhoneChat.jsx`), deadlines, proof and audit trail (Indian time). Polls every 2 s. |
| `src/gstagent/channels/` | Telegram bot (`telegram.py`: the live demo channel), WhatsApp Cloud API (`whatsapp.py`: signed webhook; needs Meta business verification) and Sarvam voice (`voice.py`: text-to-speech, speech-to-text). Prototype sends only to one demo chat. `live.py` runs W1 on them. |
| `src/gstagent/language.py` | Supported languages (Hindi, Bengali, Telugu, Marathi, Tamil, Gujarati, Kannada, Malayalam, Odia, Punjabi, English), GSTIN/PAN masking, translation. Each message goes out in the recipient's language. |
| `src/gstagent/llm.py` | The one place that calls an LLM, always for schema-checked JSON. `LLM_PROVIDER` picks Gemini (default, free), Groq (free), Claude (paid) or Lyzr (text only; photos go to Gemini); a busy Gemini falls back to Groq. |
| `src/gstagent/snapshots.py` | What GSTR-2B showed about a bill's supplier, timestamped and hashed (W3 evidence). |
| `src/gstagent/matcher.py` | Bills vs GSTR-2B in 4 tiers (exact, normalised, fuzzy, anchored), with a plain reason on every row. |
| `src/gstagent/guard.py` | Number guard: blocks any message containing a figure (or a lakh/crore word) the case did not compute; `same_figures` checks a translation carries exactly the draft's figures. Translations get figures as tokens, never the numbers. |
| `src/gstagent/readback.py` | Owner's read-back before filing: what matches, what's held back and why, computed in Python; the translation must carry the same numbers. |
| `src/gstagent/today.py`, `portfolio.py` | What needs the CA now across every client; the client list with who each waits on. |
| `src/gstagent/credit.py` | Every money total computed once, so the Return pack, Owner view, Cases and Ask never disagree. |
| `src/gstagent/tally.py` | Builds an import file for Tally from purchase bills. Nothing is posted automatically. |
| `src/gstagent/trace.py` | One case from the bill to the audit trail, each step with its source. |
| `src/gstagent/bill_checks.py` | The bill review's checklist: pass, fail, check or can't tell. |
| `src/gstagent/gstr3b.py`, `ewaybill.py` | A GSTR-3B draft and a draft e-way bill from figures we already have; nothing is filed. |
| `src/gstagent/owner.py` | The shop owner's phone page, in their language. |
| `src/gstagent/assistant.py` | Ask: the CA's questions about one client's month, answered only from computed figures. |
| `src/gstagent/practice.py` | The public demo's sample practice: fictional clients part way through the month. |
| `src/gstagent/mock_gstn/` | **Simulated** GST portal: GSTR-2B (GSP-documented JSON shape), IMS view/save, "supplier files GSTR-1A" trigger. |
| `src/gstagent/synth/` | Synthetic data generator with seeded scenarios. |
| `data/synthetic/` | Generated data for a fictional QRMP trader in Mysuru, period 10/2026. |
| `data/real_cases/` | Git-ignored: a CA's real month for the field test (`docs/real-cases.md`). Never committed. |
| `Dockerfile` | The public demo: offline dashboard, sample data, no keys (deployed on Render from `main`). |


</details>

<details>
<summary><b>📜 Rule cards and synthetic scenarios</b></summary>

### Rule cards

| Rule | Versions | Notes |
|---|---|---|
| `gst.time_bar` | 2 (*verify*) | Estimates the three-year anniversary from the applicable due date. Verify extensions, exceptions, filing history and portal access. |
| `gst.gstr3b_lock` | 2 (*verify*) | Table 3.2 auto-filled values from November 2025. Check Table 3.1 independently. |
| `gst.rcm_rent` | 3, 4 (*verify*) | Entry 5AB only. Check service receipt, landlord, jurisdiction and composition status. No automatic ITC. |
| `itc.blocked_17_5` | 2 (*verify*) | Limited code screen. A missed match leaves eligibility unverified. |
| `notice.reply_time` | 2 (*verify*) | Compare the printed date with the applicable period. Require service and calendar evidence where needed. |
| `msme.payment_due` | 2 (*verify*) | Use confirmed acceptance and payment terms. Review mixed activities and unknown facts. |
| `gst.filing_calendar` | 1 | Monthly 11th/20th; QRMP IFF 13th, PMT-06 25th, 3B 22nd/24th; composition CMP-08 18th |
| `ims.treatment` | 1 (Oct 2024), 2 (Oct 2025) | No action = deemed accepted at GSTR-2B generation; Pending is never deemed accepted later (stays until acted on or 16(4)); credit notes may be Pending from Oct-2025 period; BoE accept/pending only; reverse-charge records are outside IMS |
| `gst.tax_split` | 1 | Same state → CGST + SGST in equal halves; different states → IGST only (IGST Act s.5, 7, 8; CGST Act s.9). SEZ/imports not detected, so a mismatch is a review |
| `gst.rate_check` | 1 (to 21 Sep 2025), 2 (to 31 Jan 2026), 3 (from Feb 2026, *verify*) | Judged on the invoice's own date; never auto-reject. v3: 28% is no longer a rate |
| `gst.hsn_rate` | 1 (*verify*) | Is the rate one the schedule lists for the HSN code; 17 codes, others say "can't tell"; nil rates not checked |
| `gst.hsn_digits` | 1 | Enough HSN digits on a B2B invoice |
| `gst.late_fee` | 1 (*verify*) | Late fee and interest for a late GSTR-3B (s.47, s.50) |
| `itc.amount_mismatch` | 1 (*verify*) | Supplier reported a different amount: claim what GSTR-2B shows, the rest waits |
| `itc.time_limit_16_4` | 1 | 30 November after the financial year, or the annual return date if earlier (pass `annual_return_filed_on`). With `filing_scheme`, also the last GSTR-3B that can carry the claim: October's for monthly filers (due 20 Nov), the Jul–Sep quarter's for QRMP filers (due 22/24 Oct) |
| `itc.gstr1a_flow` | 2 (*verify*) | A GSTR-1A record shows in IMS once saved; its ITC lands in the GSTR-2B of the period whose GSTR-1 due date (11th, or 13th for quarterly) it beats, Rule 60(7)(iia). v1 used the 14th |
| `itc.evidence_pack` | 1, 2 (*verify*) | *Shaurya Alloys* para 103(vi): proof such as invoices, e-way bills, transport receipts, weighbridge slips, stock and consumption records (examples, not a checklist; no score). v2 lists bank payment and toll receipts as other useful proof. Binding only in Punjab, Haryana and Chandigarh; never a guarantee |
| `itc.supplier_reported` | 1 (to Sep 2022), 2 (adds 16(2)(ba) from Oct 2022) | ITC at risk if the supplier has not reported, or if the ITC is restricted under Section 38; reporting is never treated as proof of payment |
| `itc.credit_note` | 1 (Oct 2025 to Oct 2026), 2 (from Nov 2026) (*verify*) | A supplier's credit note: goods sent back → reduce the full GST; a discount → v1 needs it agreed before the sale (s.15(3)(b) as it stood; Notification 16/2025-CT), v2 drops that need (Notification 03/2026-CT); not known → keep Pending. The CA decides; nothing is reduced by itself |
| `itc.rule_37a` | 1, 2 (*verify*; v2 corrects the notification cited) | Supplier's GSTR-3B missing on 30 Sep after the FY → reverse by 30 Nov, re-avail when filed; a year-end check, not a payment detector |
| `demand.section` | 1 (to Oct 2024), 2 (from Nov 2024, *verify*) | Demands for FY 2024-25 onwards under Section 74A; earlier years under 73/74 |
| `gst.drc01c_trigger` | 1 | More than ₹25 lakh **and** more than 20% (Council minutes, not rule text) |
| `ewb.number_format` | 1 (12 digits), 2 (14 digits, from 1 Jan 2027, *announced*) | The live "rules keep changing" demo |
| `ewb.validity` | 1 (100 km/day), 2 (200 km/day from 2021) | Midnight-of-next-day counting |
| `ewb.extension` | 1, 2 (adds 360-day cap from 2025) | 8 hours after expiry (rule); 8 hours before (portal) |
| `ewb.doc_age` | 1 | No EWB for documents older than 180 days (from 2025) |
| `ewb.threshold` | 1 (*verify*) | A consignment over ₹50,000 needs an e-way bill |
| `ewb.vehicle_no`, `ewb.pin`, `ewb.distance` | 1 (vehicle and distance *verify*) | Format checks for a draft e-way bill |
| `ewb.circular_64` | 1 | Minor errors (para 5(a)-(f)); output is a draft for a professional |
| `tds.deductor_gate` | 1 | Individual/HUF deducts only above ₹1 crore (business) / ₹50 lakh (profession) last year |
| `tds.contractor` | 1 | ₹30,000 / ₹1,00,000; 1% / 2% / 20% no PAN; base excludes GST |

**Adding a rule change** (the stage demo): copy the current card to `<id>@<n+1>.yaml`, set the new
`effective_from`, close the old card with `effective_to`, update `params`, `citations` and `examples`,
then run `uv run pytest -q`. The engine refuses overlapping windows and cards without logic.

Cards marked `verify_before_release: true` still need independent verification. The six corrections above
replace erroneous interpretations in the same legal periods. The originals remain byte-for-byte in
`src/gstagent/rules/retired/`, outside the executable card directory. No professional sign-off is implied.

### Checking the six revised rules

- **Deadlines** estimates old GSTR-1 and GSTR-3B anniversaries using the current scheme. Enter a verified extension in the calculator when applicable. Check historical filing status separately.
- **Supplier payments** uses known supplier records. Optional purchase register columns are `accepted_on` (after any timely written objection was resolved), `agreed_days` (including zero), `no_written_terms` (yes/no), `paid_on` (full payment only) and `balance_due` (unpaid amount). Use DD-MM-YYYY for dates. Leave uncertain values blank. The standalone calculator also accepts delivery and written objection history or a written due date. Two fictional confirmations in the sample show a due date and an overdue date. Other bills without acceptance remain for review.
- **GSTR-3B** shows field-specific guidance. For ordinary taxable domestic commercial rent, enter the service receipt date, supplier location and property state. State inputs use two-digit GST codes. Confirm the recipient scheme, jurisdiction and treatment separately. Payment means the earlier of the book entry and bank debit. A self-invoice deadline is separate from the tax point. Missing evidence, special cases and transition dates can require manual review.
- **Notices** shows conflicting reply dates separately and preserves hearing dates. The rule calculator accepts verified service, the actual ASMT-10 response period or documented further time, and a REG-17 deadline independently checked against the office calendar. It does not fetch holiday calendars or confirm extensions. Check the original notice and portal before acting.
- **Bill checks** flags potential section 17(5) categories. Confirm actual use and exceptions before claiming. No match cannot establish eligibility.

Source checks include [Rule 47A](https://www.gstcouncil.gov.in/sites/default/files/2024-10/ct-20-2024.pdf),
[composition relief, paragraph 8](https://gstcouncil.gov.in/sites/default/files/2025-01/cir-245022025-cgst.pdf),
[Table 3.2](https://cgstcustvmzone.gov.in/returns-advisory-on-reporting-values-in-table-3-2-of-gstr-3b/),
[three-year advisory](https://cgstcustvmzone.gov.in/returns-advisory-to-file-pending-returns-before-expiry-of-three-years-3/)
and the [MSMED Act, sections 2 and 15](https://www.indiacode.nic.in/bitstream/123456789/19412/1/msme_act_2006.pdf).
The active cards give the statutory references. Tests include `tests/test_rule_review.py` and the worked examples.

### Synthetic scenarios (`data/synthetic/expected_matches.json`)

All names, GSTINs (checksum-valid), phone numbers and amounts are fictional.

| Scenario | What the agent should do |
|---|---|
| clean (25 bills) | Match exactly; nothing for the CA to look at |
| invoice number punctuation differs | Match (normalised) and say how |
| bill dated on receipt, 3 days late | Match (normalised) and say how |
| OCR read 0 as O in invoice number | Match (fuzzy), ask to confirm |
| supplier not filed, will file when chased (2 bills) | Missing in 2B → chase → `POST /mock-gstn/events/supplier-files-gstr1a` → re-match |
| supplier not filed, stays silent | Missing in 2B → escalate, recommend IMS Pending with reason |
| supplier keyed ₹45,000 instead of ₹54,000 | Amount mismatch, ITC at risk, ask supplier to amend via GSTR-1A |
| GSTIN 'Z' misread as '2' | Repair (checksum passes) and match |
| GSTIN unreadable | Anchored match on invoice + date + amount; ask for a clearer photo |
| same bill photographed twice | Duplicate, counted once |
| Aug 2025 bill at 12% filed late | Valid old rate; Section 16(4) deadline 30 Nov 2026 |
| post-reform bill at 12% | Rate needs review; don't reject |
| supplier credit note | Matched; IMS credit-note rules apply |
| invoice in 2B with no bill | Ask the owner; Pending; Reject only after CA review |
| e-way bills | One normal, one near expiry (extension window), one detained over a one-character vehicle typo (Circular 64 para 5(f)) |


</details>

## What is real, simulated or done by hand

**Real:** sign-in (email and password), clients and their uploads (GSTR-2B JSON, purchase register CSV, bill photos),
bill reading with Python checks, rule cards, the agent and its approvals, messages in 11 languages over Telegram
(voice through Sarvam), the CA dashboard, team roles, and the drafts (GSTR-3B Table 4, e-way bill).

**By hand, on purpose:** the CA downloads GSTR-2B from the GST portal and uploads it; IMS actions (Accept / Pending /
Reject) are taken on the portal from Vouchsafe's prepared list; a person files every return. Vouchsafe has no GSP access.

**Simulated:**

- **GST portal** in the demo: simulated (`mock_gstn`). Real GSTN/GSP access is not available to student teams.
- **E-way bill portal, e-invoice IRP**: no portal connection. Vouchsafe drafts an e-way bill with a number marked
  SIMULATED and portal-format JSON; nothing is generated on the real portal.
- **Messages in the public demo**: simulated; the agent records them in each case's outbox. With `--channel telegram`
  the demo sends only to the one demo chat. In real use (`--real`) a message goes only to a person who linked their own
  Telegram chat from the client's People page.
- **IMS actions in the demo**: saved on the mock portal only, on the CA's click. A credit note's Accept carries the
  input credit to reduce, per tax head, as the CA chose it (full, none, or an amount they type).
- **Try to break it** (demo only): buttons on a case make one thing go wrong (the AI is down, a message doesn't send,
  the portal refuses a save, the supplier stays silent, a restart, a changed number or text, a double approval), each
  marked SIMULATED, and show what caught it and how the case recovered. Only faults that fit the case's step are offered.
- **Credit notes (W4) for real clients**: off unless `W4_REAL=1`, until a CA has checked its recommendations.
- **WhatsApp**: adapter built (`channels/whatsapp.py`), but Meta locks a new account until the business is verified,
  so the prototype uses a Telegram bot.
- **Voice**: Sarvam STT/TTS (`channels/voice.py`), tested live.
- **JanAI Café**: no public API. The CA can send a café helper ("Kavya", fictional) to check a W1 bill in person;
  the request goes out like any W1 message (demo chat only) and the helper's reply runs the same W1 steps.
- **Filing**: never. Simulated hand-off only.


## Pattern ledger (provenance)

Ideas we borrowed are listed here. All code in this repo is our own; the
dashboard's small UI parts are adapted from IPO SHERPA, built by members of this team (credited in each file).

| Idea | Seen in | How we implemented it |
|---|---|---|
| Schema as single source of truth; deterministic checks with citation and fix steps; seeded demo data; "professional signs off" gate | IPO SHERPA (cjagadheesh/Automated-IPO-Drafter) | `models.py`, rule cards with citations, `synth/`, approval model |
| Dashboard UI kit (card, badge, stat tile, theme), readiness arc, audit-trail layout | IPO SHERPA (same team) | `frontend/src/components/ui/` (with `Readiness.jsx`), `components/case/Timeline.jsx`, `index.css`; SEBI/ICDR wording removed |
| Tiered reconciliation with a reason per row | KedarDamale/Automated-Reconcillation | `matcher.py` (4 tiers, stdlib only) |
| Degrade gracefully when services fail | DoAideAi/GSTBot | `llm.py` falls back between providers; the offline demo replays recorded answers |
| GSTIN position-14 OCR repair | TrustBill AI (IJERT, May 2026) | `gstin.py`, but only when the checksum passes and never for D/C GSTINs |
| "No model ever produces a figure" | Pucca (idea credit; source not found) | `guard.py` |


---

<p align="center"><sub>Vouchsafe prepares; a person files. Every figure in the demo is fictional and every portal is simulated.</sub></p>
