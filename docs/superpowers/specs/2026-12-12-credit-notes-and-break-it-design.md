# Credit-note cases, a "Try to break it" panel, and a CA field check

Status: draft for approval, 13 Dec 2026. Built in about two days, before the final round.

## Why

Vouchsafe already confirms deliveries (W1), chases supplier corrections (W2) and keeps evidence for a supplier
cancelled from a past date (W3). Two gaps remain:

1. **Credit notes have become two-sided, and Vouchsafe stops halfway.** From 1 Oct 2025 a supplier can reduce
   its output tax on a credit note only once the buyer has reversed the matching input credit (CGST Act s.34(2)
   proviso). From the October 2025 tax period IMS lets the buyer keep a credit note Pending for only one tax
   period, and on Accept the buyer declares how much input credit to reduce. From 1 Nov 2026 a discount given after
   the sale no longer needs an agreement made beforehand (new s.15(3)(b)), so far more GST credit notes will land in
   buyers' IMS. Today the agent tells the CA "the supplier should issue a credit note" and goes no further. The
   IMS board shows a reversal figure but nobody asks the shop what the credit note is for. Worse, the sample
   credit note HF/CN/07 is wrongly *added* to the claim today.
2. **The agent's recovery is invisible.** Retry after a failed step, the portal refusing a save, two unclear
   answers, a silent supplier, a restart, a changed text and a double click are all handled today, but a viewer
   only sees them by luck.

A third piece is not code: a real CA works through our cases, so we can say what a CA found, with the count.

## Goals

- **Try to break it (built first):** on a case page in the demo, a person makes one thing fail on purpose and
  sees, step by step, what was attempted, what failed, which safeguard caught it, how the agent recovered, and the
  history line that records it.
- **W4, credit note:** every credit note in this month's IMS becomes a case. The agent collects the facts it can
  (is the note in the purchase register; what the owner says it was for), says plainly which facts are unknown,
  applies the credit-note rule card, and hands the CA a recommended IMS action with the input credit to reduce in
  rupees and the date by which a decision is due. The CA's click is the IMS action (simulated portal), bound to the
  hash of the exact text shown.
- **Fix the credit-note sign** in the claim, the Return pack and GSTR-3B Table 4, with regression tests.
- **Field check:** a counterbalanced protocol and result sheet for one CA, and the result (good or bad) in PLAN.md
  and the deck. Nothing is claimed before it is measured.

## Non-goals (for these two days)

- Messaging the supplier about a credit note. The CA can still do it by hand.
- Working out a partial reduction by itself. GSTR-2B no longer links a credit note to its original invoice, so
  Python cannot know how much credit was taken on it. A partial figure is typed by the CA (below).
- The reliability scoreboard, the rule-change drill, the "credit at risk" read-out and the consent ledger. They
  are later items in the research report. No other new features.

## Anti-goals (a failure even if it works)

- The agent accepting, keeping Pending or rejecting a credit note in IMS by itself. Only the CA's click does.
- Inferring a fact the case does not have. Being in the purchase register proves the document exists, not that
  goods came back, that credit was taken on the original bill, or that it was already reversed.
- A break-it fault that leaks into real mode, into another visitor's copy, or into anything sent to a real phone.
- A fault presented as if it really happened. Every one says SIMULATED.
- A figure the case did not compute or the CA did not type. The number guard covers W4 texts like the others.
- English-only. The question to the owner goes in the owner's language, by voice, like W1.
- A W4 recommendation reaching a real client before a CA has checked the logic.

## Constraints (from AGENTS.md)

The LLM only reads the owner's reply; rules and Python decide. Money is `Decimal`, dates are `date`. Law-facing
facts live in versioned rule cards with citations and examples. Tests run offline with recorded replies. Every
outward action waits for approval. Plain, short words for the owner and the CA. The existing design language,
human approval, fictional demo data and SIMULATED portal labels stay as they are.

## Approaches considered

1. **Plan A (chosen by Dakshan): one new workflow, plus showing recovery, plus a CA field check.** The credit-note
   rules are the newest buyer-side law and land on every CA every month; the panel mostly exposes recovery that
   already exists.
2. **Plan B: only proof** (the break-it panel, a reliability scoreboard of repeated runs against a rules-only
   baseline, and the field check). Less risk, but nothing new for a CA to see.
3. **A wider credit-note feature** (supplier messages, computed partial reductions, linking to the original
   invoice). Too big for two days, and the linking cannot be done from GSTR-2B data.

## Design

### Try to break it

A "Try to break it" row in the demo box on a case page (`DemoControls`). Demo mode only: `POST /api/demo/fault`
returns 404 in real mode. Each button arms one fault for the next step of that visitor's own workspace, then
disarms it. **Only the buttons that make sense for the case's current state are shown** (for example "Portal
refuses the save" only while an IMS action waits; "Supplier stays silent" only on a W2 case waiting for a filing).

After a fault, the panel shows five lines, in this order, from the case history:

1. **Tried:** what the agent was doing ("Reading the shop's reply").
2. **Failed:** what was made to fail, marked SIMULATED.
3. **Caught by:** the safeguard ("Nothing is sent until the step finishes").
4. **Recovered:** what the agent did next ("Waiting for Try again" / "Handed to the CA").
5. **Recorded:** the history line, with its time, that proves it.

| Button | What is made to fail | Safeguard and recovery (machinery that exists today) |
|---|---|---|
| AI is down | the next `classify` or `translate` call raises `LLMError` | reading a reply: the step fails, nothing is sent, the case shows "A step failed. Try again", and Try again succeeds. Translating: the message is shown in English with a note |
| Message doesn't send | the next delivery raises the channel's error | the step fails, nothing is recorded as sent, and Try again sends it once |
| Portal refuses the save | the mock portal answers 503 to the next IMS save | `ims.save_failed` goes in the history and the CA is handed the case |
| Supplier stays silent | three days pass at once on a W2 case | after `MAX_CHECKS` re-checks the case goes to the CA |
| Unclear answer | sends "Let me check" as the reply | asks again, and after `MAX_ASKS` hands to the CA |
| Restart | closes the agent and opens it again from its saved checkpoint | the case continues at the same step. The demo workspace keeps its checkpoints in a file, not in memory, so this is real |
| AI changes a number | the existing guard test | the number guard blocks the text |
| Text changed after it was shown | approve with the hash of the shown text after one word of the draft is changed | the approval does not count ("declined (text changed since shown)"); nothing is sent |
| Approve twice | the same approval is sent a second time | the second is refused (the case no longer waits for it); the action ran once |

Each fault applies to that visitor's copy of the practice only. Nothing in the panel sends to a real phone:
faults on delivery stay inside the simulated channel.

### W4: credit note

**Opening cases.** `cases.credit_notes(portal, books, period, shop)` opens one case per credit note (`doc_type`
CRN) in this period's IMS records, with case id `W4:<portal key>`. Reverse-charge records are outside IMS
(`ims.treatment`) and open no case. A credit note in GSTR-2B with no match in the register opens a W4 case, never a
W1 "did it arrive?" case, and leaves the matcher's "on the portal, no bill" line. `demo.cases_for` adds W4 next to
W1 to W3.

**Facts, kept separate.** Each is `yes`, `no` or `unknown`, and is never inferred from another:

| Fact | Where it comes from |
|---|---|
| `in_register`: the note is in the purchase register | the register |
| `reason`: returned, discount, other or unknown | the owner's answer (asked every time, also when the note is in the register) |
| `credit_taken_on_original`: input credit was taken on the bill(s) it reduces | unknown from GSTR-2B; the CA confirms it |
| `already_reversed`: the shop already reversed this credit | unknown unless the register says so; the CA confirms it |

Any fact still `unknown` at hand-off is listed for the CA under "Check before deciding".

**New rule card `itc.credit_note`**, with a `rules/logic.py` function and examples:

- `@1`, from 2025-10-01: the s.34(2) proviso (the supplier's reduction depends on the buyer's reversal), the
  withdrawal of Circular 212/6/2024 (a CA certificate no longer proves the reversal), and the old s.15(3)(b)
  (a discount must be agreed before or at the time of supply, and linked to its invoices).
- `@2`, from 2026-11-01: as `@1`, but a discount needs no prior agreement (new s.15(3)(b)).
- Inputs: the facts above, the filing frequency, and the date that decides which law applies. Outputs: `reduce`
  (full | none | ca_check), `prior_agreement_needed`, and the list of facts the CA must check.
- **Which law applies is decided separately from which IMS month the note appears in.** The card is selected by
  the date of the supply or credit note as the law's transition provisions say, which the builder confirms from
  the Act and notification text. The IMS rules (`ims.treatment`) are selected by the tax period, as today.

**Citations.** Each citation is checked against the official text (e-Gazette or CBIC) before it goes in a card:
the notification bringing the s.34(2) proviso into force on 1 Oct 2025, and the notification bringing new
s.15(3)(b) into force on 1 Nov 2026. Numbers suggested from memory or by a chatbot (16/2025-CT, S.O. 4206(E);
03/2026-CT, S.O. 5791(E)) are leads to check, not facts. A number that cannot be confirmed is left out and the card
says "notification to be confirmed". The same check covers `ims.treatment@2`'s citation of 16/2025-CT for s.38.

**Status and deadlines, kept separate.** The case and the IMS board name four different states:

- *Waiting for the CA:* Vouchsafe's own state. Nothing is in IMS yet.
- *Pending in IMS:* the CA chose Pending and it was saved. A credit note may stay Pending for one tax period
  (`ims.treatment@2`).
- *No action:* nothing was saved in IMS. It will count as accepted when the GSTR-2B is generated.
- *Counts as accepted:* the GSTR-2B for that period was generated with no action, or a Pending note ran out of time.

The deadline shown is computed from the period of the GSTR-2B the note appears in: the CA must decide before the
GSTR-3B for that period is filed, with its due date from `gst.filing_calendar` (quarterly for a QRMP filer). For a
Pending note, the last day is the due date of the following period's GSTR-3B. To confirm with a CA: what "one tax
period" means for a quarterly filer.

**Graph.** Add `W4` to `CaseState.workflow` and to `open_case`'s routing.

1. `w4_ask`: draft a message to the owner, translated to their language and sent as a voice note:
   *"{supplier} sent a credit note {note} dated {date} for {GST}. Was it for goods you sent back, a discount,
   or do you not know about it?"* (when the note is in the register, it starts "You recorded a credit note …").
   It goes through `message()`, the number guard and the owner's approval, like W1.
2. `w4_wait` then `w4_understand`: `classify` gets the W4 labels `returned`, `discount`, `not_known` and
   `unclear`. As in W1, `unclear` asks again up to `MAX_ASKS` times, then hands to the CA.
3. `handoff_draft` for W4 writes what the CA sees: each fact with its source, the card's outcome, "Check before
   deciding" for every unknown fact, the deadline, and one recommendation:
   - reason returned or (discount and no prior agreement needed): **Accept, and reduce input credit by {GST}**,
     provided the CA confirms credit was taken on the original.
   - discount where the rule needs a prior agreement: **check that the discount was agreed before the sale**, and
     "From 1 Nov 2026 this check is no longer needed (rule itc.credit_note@2)".
   - not_known or unclear: **keep it Pending** until {deadline}.
4. `ca_decide` for W4 offers:
   - **Accept, reduce by {GST}** (the full GST, per tax head).
   - **Accept, reduce by another amount**: the CA types the amount per tax head (IGST, CGST, SGST, cess), with a
     reason. Each must be at least ₹0 and at most that head's GST on the note.
   - **Accept, no reduction**, with a reason.
   - **Pending**, with a reason. **Reject**, with a reason.
   `ca_ims` sends the IMS save with `itc_reduce` per tax head. The mock portal stores it and the IMS board shows it.
   The text the CA approves states the exact figure, so the hash covers it.

**Feature flag.** W4 is on in demo mode. For real clients it is off unless `W4_REAL=1` is set, and stays off
until a CA has checked the recommendations. With it off, a real client's credit notes stay on the IMS board as now
(with the sign fixed).

**Offline and demo.** `demo.offline_classify` reads the three W4 answers from fixed words. The demo quick replies
on a W4 case are "Sent goods back", "Discount", "Don't know" and "Let me check". Every reply heard in a demo
language comes from `demo_translations.json`.

**Sample data.** HF/CN/07 (Hassan Fertilisers, ₹150 GST, in the register) becomes a W4 case. Add one credit note
that is not in the register, for a discount, from a supplier the shop already buys from. Both are dated October,
so the `@1` "prior agreement" branch shows on stage. Two more practice clients get a credit note from the
generator, so W4 is not a single demo case.

**Where a CA sees it.** W4 cases appear in Cases and Today like the others, named "Credit note". The case page
uses the existing Journey, Timeline and DecisionPanel. On the IMS board a credit-note row with a W4 case has no
buttons of its own and links to its case, so there is only one way to act on it, and that way is bound to the hash.

### The credit-note sign in the claim

Today HF/CN/07 is added to "Ready to claim" and to GSTR-3B 4(A)(5). Fix it in the shared code (`credit.py`,
`readback.py`, `gstr3b.py`), per tax head:

- An accepted credit note reduces 4(A)(5) by the amount declared to reduce, the way GSTR-2B nets it.
- While its case waits for the CA or the note is Pending in IMS, the claim is unchanged and the Return pack lists
  "Credit note waiting for a decision: may reduce credit by ₹X".
- A net total below zero is shown as a negative figure, never hidden or clamped to zero.

To confirm with a CA: netting in 4(A)(5) rather than a reversal in 4(B)(2).

Regression tests: a positive invoice adds to the claim; a credit note accepted with full reduction subtracts; with
zero reduction it subtracts nothing; with a partial reduction it subtracts exactly the typed amount; a period whose
credit notes exceed its invoices gives a negative net; and each case is checked per tax head (IGST, CGST, SGST,
cess). Every dashboard total that the change moves (Return pack, GSTR-3B Table 4, IMS board, Today, Portfolio,
Owner, Impact) is checked against the new figures.

### CA field check

`docs/field-check.md`: a one-page protocol and result sheet, run by the team, not by code.

- **Main version:** a practising CA works through 12 of our cases (W1 to W4). Six are done by hand first, then
  with Vouchsafe; the other six with Vouchsafe first, then by hand. Which six go first is fixed on the sheet before
  the session.
- **Recorded per case:** whether the CA's final answer was right (against the answer agreed before the session),
  the minutes each way, every time the CA overrode Vouchsafe's recommendation and why, and any case left unresolved.
- **Reported:** accuracy each way (x out of 12), the median minutes each way, the overrides and the unresolved
  cases, all in full.
- **Fallback, if the CA has under an hour:** the CA reads the 12 cases and writes the right outcome before seeing
  ours. Report agreement as x out of 12, with every disagreement in full.

The result goes in PLAN.md, the README proof section and the deck, with the CA's name only if they agree in
writing. If no CA is reachable in time, nothing is claimed.

## Order of work

1. The break-it endpoint and panel, the two approval demonstrations, and demo checkpoints kept in a file.
2. The credit-note sign fix and its regression tests.
3. The `itc.credit_note` card (`@1`, `@2`), with citations checked.
4. W4: cases, facts, graph, CA decision with typed amounts, mock IMS `itc_reduce`, statuses and deadlines,
   feature flag, sample data and fixtures.
5. The frontend for W4 (names, quick replies, decision form, IMS board link and states).
6. `docs/field-check.md`; README, CHANGELOG and PLAN.md.

Built on a new branch from `main`. Before merging: `uv run pytest -q` (whole suite), `npm run build`, and a
click-through of the offline dashboard: every break-it button once, a W4 case to each CA choice, and every total
listed above.

## Left to the builder

The exact wording of texts, names of helper functions, where the panel sits in the demo box, and which supplier
issues the new sample credit note.
