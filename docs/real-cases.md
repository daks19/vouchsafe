# Running a CA's real month (field test)

> **Use [the field-run plan](field-run.md) instead.** It runs the product (`--real`): the CA adds the client and
> uploads the files on screen, and the staff member links their own Telegram. This page is the older file-based way,
> kept as a fallback if the product can't be used on the day.

For the CA field comparison (one CA, one consenting shop, signed consent form Part 2). Real data never goes in
this repo (`data/real_cases/` is git-ignored), never through a free AI tier, and never on a public host: the
dashboard refuses all three.

## The folder

Make `data/real_cases/` with four files:

| File | What | Where it comes from |
|---|---|---|
| `scenario.json` | `{"period": "112026", "today": "2026-12-15", "receiver": "Ravi (receives goods)", "cancelled": null, "workflows": ["W1"], "real": true}` | You. `period` is MMYYYY; `receiver` is the staff member who signed Part 2 |
| `gstr2b_<period>.json` | The month's GSTR-2B | The CA downloads it from the GST portal (JSON). Amounts may sit per invoice or in per-rate `items`; both load |
| `books.csv` | The shop's purchase register, one row per bill | The CA's export (Tally or Excel), saved as CSV with these columns: `supplier_gstin,supplier_name,invoice_no,invoice_date,taxable_value,rate,igst,cgst,sgst` (dates dd-mm-yyyy) |
| `profile.json` | The shop: GSTIN, name, state code, scheme, language | Copy `data/synthetic/profile.json` and edit |

For `books.csv`, start from [the purchase register template](purchase-register-template.csv): the right header row,
one invoice and one credit note (`doc_type` INV, CRN or DBN). Replace the two sample rows with the shop's bills.

`"workflows": ["W1"]` keeps only "on the portal, no bill in the books" cases: the ones the test is about. W2 would
message suppliers, which the consent form rules out.

## Run it

1. In `.env`: a paid key (`LLM_PROVIDER` and its key), `PAID_LLM=yes`, and `TELEGRAM_DEMO_CHAT` set to the staff
   member's chat (they message the bot once first). Put it back to the demo chat after the test.
2. `GSTAGENT_DATA=data/real_cases uv run python -m gstagent.dashboard --lang <shop language> --channel telegram`
3. Open http://localhost:8000. Each "no bill" invoice is a W1 case: the CA approves each question, the staff member
   answers by voice, the CA decides.
4. Time each case and fill the table in the field-test plan. Delete the folder by 31 Jan 2027 (or sooner if asked).
