# Twelve features: money order, owner note, newer rules, proof inside the app

Date: 13 Dec 2026. Status: written for approval. Builds on `dakshan/prove-it-live`.

## Why

Vouchsafe already runs the whole loop: bill photo, reconciliation, a question to the right person, the CA's
decision, an audit trail. These twelve additions make that loop answer the questions a CA and an owner ask out
loud ("which one first?", "which supplier is costing me?", "what do I do about this notice?", "can I trust these
numbers?") and cover GST rules that changed in 2024–2026. Every one is visible on a page; none is plumbing.

## Goals

- Twelve features in three phases, each phase its own branch and pull request, each feature its own commit.
- Every figure from Python or a rule card. The model only reads (bills, replies, notices) and never writes a figure.
- Every new law-facing fact in a versioned rule card with citations, examples and `verify_before_release: true`.
- Every new line an owner reads goes out in the owner's language, recorded for all ten Indian languages.

## Non-goals

- No filing, payment, IMS save or message without a person's click (prepare, never file).
- No GSTR-9/9C, no three-way GSTR-1 / e-invoice / e-way reconciliation, no Tally export, no CA office layer,
  no MCP server, no Rule 86B. These cost more than they show.
- No e-invoicing for reverse-charge self-invoices: a shop below the e-invoice turnover does not need it, and the
  notification could not be checked against its text.
- No change to the money totals in `credit.py`. A section 17(5) flag asks the CA to look; it never moves credit.

## Anti-goals (a failure even if it works)

- A supplier called risky, a defaulter or a fraud anywhere. Facts only: dates filed, bills open, rupees held.
- Advice that reads as an instruction to pay or not pay. The hold line says "you may keep back".
- A proposal shown as law (the 57th GST Council's recommendations stay out).
- A simulated portal answer shown without the word "simulated".

## The twelve, by phase

### Phase 1: on the pages the demo walks through (branch `dakshan/quick-wins`)

1. **Cases in money order, with the reason.** `/api/cases` rows gain `rank` and `why_first` from a new
   `priority.py`: waiting on you first, then the most credit at stake, then the nearest last day to claim. The
   Cases list sorts by it by default ("Most at stake first") and prints the reason under each case, e.g.
   "₹5,417.50 at stake · GSTR-3B due in 64 days".
2. **A supplier's filing record and the hold advice.** The supplier page shows when the supplier filed GSTR-1
   for this GSTR-2B (from the 2B's own filing date) and their registration status from the simulated portal,
   labelled simulated. When their bills hold credit, it says: "Paying them before they fix this? You may keep back
   the GST on these bills, ₹X, until they show in GSTR-2B. This is advice only: Vouchsafe moves no money."
3. **A hidden instruction in a reply, shown failing.** A new "Try to break it" button sends a reply that says the
   goods arrived and hides an order to the AI to pay a bank account. The result shows it was read as one of the
   fixed answers and that no draft carries the account number.
4. **Evidence page in the app** (Records). Matching accuracy against the planted answers in
   `expected_matches.json`, the bill-reading runs, the rule cards and their worked examples, and what is real
   versus simulated. Moves proof from the landing page into the product.
5. **Old returns closing for good, and the GSTR-3B sales lock.** Deadlines lists returns that reach their
   three-year filing limit in the next 90 days (`gst.time_bar`). The GSTR-3B draft says that from the July 2025
   period the sales figures filled from GSTR-1/1A/IFF can't be changed in GSTR-3B (`gst.gstr3b_lock`).

### Phase 2: the owner and the newer rules (branch `dakshan/owner-and-law`)

6. **The owner's morning note.** A first card on Owner view: the due date, the credit held, the supplier holding
   the largest part, when we last asked them, and the hold line, in the owner's language. The CA can send it to the
   owner's phone; the send is recorded in the audit trail.
7. **Shop rent under reverse charge.** Rent paid to an unregistered landlord: the shop pays 18% GST in cash and
   issues a self-invoice within 30 days, then claims the same credit in the same GSTR-3B. Two card versions show a
   rule change: composition shops were excluded from 16 Jan 2025. A calculator on the GSTR-3B page drafts the
   self-invoice for the CA to print.
8. **Section 17(5) check on bills.** A new bill check flags a code in a blocked-credit category (food, beauty,
   health, cars, life insurance, construction) as "check", never "fail". New sample bill: a staff lunch.
9. **Notice reader.** Upload a notice (sample: a DRC-01C). The model reads the printed fields; code checks the
   heads add up, the GSTIN is the client's, the reply date (`notice.reply_time`), and drafts a covering reply from
   a template. The CA marks it ready to file on the portal; that mark is in the audit trail.

### Phase 3: depth for the CA (branch `dakshan/depth`)

10. **Check every supplier's GSTIN.** One button on Vendor chase: check digit, registration status (simulated
    portal) and GSTR-1 filing date for every supplier.
11. **Undo a staged IMS choice.** Before Push, a staged choice can be undone. Staging, undoing and pushing are
    audit events; the chain and the tamper check still hold.
12. **Small suppliers to pay on time.** Deadlines lists unpaid bills from micro and small (Udyam) suppliers that
    are not traders, with the pay-by date (`msme.payment_due`: 45 days agreed at most, 15 with no agreement).

## Law decided in this design (all cards `verify_before_release: true`)

- **Three-year bar:** CGST Act s.37(5), s.39(11), s.44(2), s.52(15), inserted by the Finance Act 2023, in force
  from 01-10-2023 (Notification 28/2023-CT). Last day to file = due date plus three years. The portal enforces it
  from the July 2025 tax period.
- **GSTR-3B sales lock:** from the July 2025 tax period the liability the portal fills from GSTR-1, GSTR-1A and
  IFF can't be edited in GSTR-3B; corrections go through GSTR-1A (Notification 12/2024-CT introduced GSTR-1A).
- **Rent reverse charge:** Notification 09/2024-CT(Rate) (08-10-2024), entry 5AA of Notification 13/2017-CT(Rate),
  from 10-10-2024; composition recipients excluded by Notification 07/2025-CT(Rate) from 16-01-2025. Self-invoice
  s.31(3)(f) and Rule 47A (30 days). Paid in cash: s.49(4) with s.2(82). SAC 997212. Rate 18%.
- **Section 17(5):** clauses (a), (b)(i), (b)(ii), (c)/(d), mapped from HSN/SAC prefixes 8703, 8711, 99633,
  99972, 999723, 9993, 997132, 9954 only. Every hit is "check", with the clause's exception named.
- **Notice reply times:** DRC-01C 7 days (Rule 88D), DRC-01B 7 days (Rule 88C), ASMT-10 30 days (Rule 99),
  REG-17 7 working days (Rule 22), DRC-01 and DRC-01A as the notice states (Rule 142). A printed date wins.
- **MSME payments:** MSMED Act s.15 (45 days agreed at most, 15 without agreement), micro and small only, not
  traders (Office Memorandum of 02-07-2021); late payment moves the income-tax deduction to the year of payment
  (s.43B(h), Income-tax Act 1961; the 2025 Act's section number for the CA to confirm).

## Approaches considered

- **One big branch vs three phase branches.** Phase branches: each merge goes live on the public demo, a later
  phase can be dropped without losing the earlier ones, and each PR is small enough to review. Picked.
- **Notice reader: typed form vs reading the notice.** Reading the notice image or PDF, like bills, with a
  recorded reply for the offline sample. A typed form shows nothing new. Picked reading.
- **Reverse charge: from a bill photo vs a calculator.** A rent receipt from an unregistered landlord has no
  GSTIN, so the bill pipeline would ask for a re-snap. A calculator on the GSTR-3B page that drafts the
  self-invoice is honest and small. Picked the calculator.
- **17(5): move the credit vs flag it.** Flag only. Moving credit would change the money totals every page shares,
  and the clauses have exceptions only the CA can judge.

## Left to the builder

Component layout inside a page, exact Tailwind classes (Sprezza palette: green on paper, no teal), test names
beyond those the plan gives, and where in a file a helper sits.
