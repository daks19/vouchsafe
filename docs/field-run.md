# Field run (MVP phase 5)

One real CA runs one real client's month through Vouchsafe, and we measure it against how they work today. The
numbers go on one slide, and the CA's price choice settles our price. Record everything in
[field-run-sheet.csv](field-run-sheet.csv) (one row per session) and [field-run-cases.csv](field-run-cases.csv)
(one row per case). Keep the filled-in copies **outside this repo**: they hold real names and amounts.

## Who

- **One CA practice** with micro-business clients, and **one of their client shops** (a GST-registered trader).
- At the shop: the owner, and **the staff member who receives goods** (the person Vouchsafe will ask).
- From us: one person runs the laptop and the stopwatch, one takes notes.

## Before the day

1. **Consent:** the shop owner signs [the consent form](bill-consent-form.md), Part 2 (questions to the staff
   member), and Part 1 too if you will also photograph bills. Read Part 2 to the staff member in their language.
2. **Files from the CA**, for one month the CA has already worked on (so they know the true answer):
   - the client's **GSTR-2B JSON**, downloaded from the GST portal;
   - the client's **purchase register as CSV**, using [the template](purchase-register-template.csv).
3. **The laptop:** a paid AI key in `.env` with `PAID_LLM=yes`. Without it Vouchsafe refuses to open a real
   client's cases. Then run the product on the laptop only, never on a public host:

   ```bash
   uv run python -m gstagent.dashboard --real --channel telegram --live
   ```

4. **Phones:** the staff member has Telegram installed. Have a mobile hotspot ready in case the Wi-Fi drops.
5. Fill in the price options below (option C's amount) so every CA hears the same three.

## Session 1: the CA (about 40 minutes)

1. **How long it takes today** (before showing anything). Ask the CA how they find this client's "on the portal,
   no bill" invoices for a month, and how long it takes: either time them doing it on this month (stopwatch:
   `minutes_current`) or record their estimate and say so in `notes`.
2. **Set up the client in Vouchsafe** (stopwatch: `minutes_setup`, from *Add client* to the cases on screen):
   sign up, *Add client*, upload the GSTR-2B and the purchase register.
3. **Go through the cases with the CA.** For each case, one row in the cases sheet:
   - `workflow` and `amount` as shown;
   - `real_followup`: does the CA agree this needs a follow-up? (yes / no / not sure);
   - `ca_knew`: had the CA already spotted it? A real follow-up the CA had *not* spotted counts as an error
     caught.
4. **Only W1 cases go out.** The consent covers questions to the shop's staff, not suppliers: don't approve any
   W2 message and don't link suppliers.
5. On **People**, copy the staff member's link and send it to them (SMS or WhatsApp).

## Session 2: the shop (about 20 minutes, same day or next)

1. The staff member taps the link and presses Start (`linked` in the session sheet).
2. The CA (or the owner) approves each W1 question. For each case record `sent_at`, and when the answer arrives,
   `replied_at`, the language, whether it was a voice note, and the answer in the staff member's words.
3. `read_right`: did Vouchsafe read the answer correctly (arrived / still coming / never ordered)? Ask the staff
   member if unsure.
4. The CA decides each case in the dashboard (`ca_decision`). Stopwatch from the first approval to the last
   decision: `minutes_with_vouchsafe`.

## The five questions (ask exactly these, at the end of each session)

1. What was easiest to understand?
2. What was confusing or slow?
3. Did it show you anything you had missed? What?
4. Would you trust the answer it brought back enough to act on it in IMS? Why or why not?
5. Would you recommend it to another CA or shop owner: yes, no, or only after a change? Why?

## The price question (the CA only)

Read the three options exactly as written. The trader uses Vouchsafe free; the CA pays.

| Option | Price |
|---|---|
| A | ₹499 a month, up to 25 clients |
| B | ₹999 a month, up to 75 clients |
| C | ₹____ per active client a month (a client with at least one case that month) |

Record `A`, `B`, `C` or `none` in `price_choice`, and their reason in `notes`.

## Quotes and photos

Ask before quoting anyone by name or taking a photo (`quote_ok`: yes / name withheld / no). Without a yes, the slide
says "a Bengaluru CA" (or wherever they are) and shows no faces, names, GSTINs or amounts that identify the shop.

## What goes on the slide

From the sheets, one line each:

- minutes to find no-bill invoices: today vs with Vouchsafe (`minutes_current` vs `minutes_setup` +
  `minutes_with_vouchsafe`);
- cases opened, real follow-ups, and **errors caught that the CA had missed**;
- questions sent, answers received, median minutes to an answer, answers read correctly;
- the price choice, and one quote if allowed.

Say plainly what it is: one CA, one shop, one month. It shows the loop works on real data; it is not a survey.

## Afterwards

Delete the client in Vouchsafe and the laptop's `var/` folder for it by **31 Jan 2027**, as the consent form
promises (or sooner if asked). The filled-in sheets stay outside the repo.
