# Bill-reading accuracy (synthetic photos)

40 fictional bill photos, 15 fields each. Models that answered: gemini gemini-3.5-flash-lite ×33, groq qwen/qwen3.8-27b ×5, gemini gemini-3.6-flash ×2.

- **Fields read right:** 564/600 (94%); left blank as unclear: 1; read wrong: 35.
- **Bills with every field right:** 29/40 (72%).
- **Wrong reads the validators stopped:** 7; **slipped through:** 3; correct bills stopped anyway (false alarm): 1.
- **Wrong invoice dates:** 4, of which slipped past the date check: 2.
- **Silent errors** (a bill with a wrong field that nothing stopped): with Vouchsafe's checks 3/40 (8%); the same reads with no checks 10/40 (25%).
- **Baseline, a plain one-prompt reader with no checks:** silent errors 10/40 (25%).

| Field | Right |
|---|---|
| supplier_name | 39/40 (98%) |
| supplier_gstin | 35/40 (88%) |
| buyer_gstin | 34/40 (85%) |
| doc_type | 40/40 (100%) |
| invoice_no | 40/40 (100%) |
| invoice_date | 36/40 (90%) |
| invoice_date_printed | 35/40 (88%) |
| place_of_supply | 40/40 (100%) |
| hsn | 38/40 (95%) |
| taxable_value | 39/40 (98%) |
| rate | 37/40 (92%) |
| igst | 39/40 (98%) |
| cgst | 37/40 (92%) |
| sgst | 37/40 (92%) |
| total | 38/40 (95%) |

| Bill | Outcome | Wrong fields | Checks that fired | Photo |
|---|---|---|---|---|
| hard_01 | correct | - | - | sep - tilt×2 blur 1.8 dark 80 fade 130 crease |
| hard_02 | caught | buyer_gstin, hsn, cgst, sgst | arithmetic, arithmetic | sep / tilt×3 blur 1.8 dark 50 fade 130 crease |
| hard_03 | caught | supplier_gstin, buyer_gstin, invoice_date, invoice_date_printed, hsn | gstin | sep / tilt×3 blur 2.2 dark 100 fade 130 crease |
| hard_04 | correct | - | - | sep . tilt×3 blur 1.4 dark 80 crease |
| hard_05 | caught | supplier_gstin, buyer_gstin, invoice_date, invoice_date_printed, taxable_value, rate, cgst, sgst, total | gstin, arithmetic, arithmetic | sep / tilt×2 blur 2.2 dark 100 fade 100 crease |
| hard_06 | correct | - | - | sep . tilt×3 blur 1.4 dark 50 fade 100 crease |
| hard_07 | correct | - | - | sep / tilt×3 blur 1.8 dark 100 fade 60 crease |
| hard_08 | correct | - | - | sep - tilt×3 blur 2.2 dark 50 crease |
| hard_09 | correct | - | - | sep . tilt×2 blur 1.4 dark 50 fade 60 crease |
| hard_10 | caught | supplier_gstin | gstin | sep - tilt×2 blur 2.2 dark 50 crease |
| hard_11 | correct | - | - | sep - tilt×3 blur 2.2 dark 50 fade 100 |
| hard_12 | correct | - | - | sep . tilt×3 blur 1.4 dark 80 fade 60 crease |
| hard_13 | correct | - | - | sep . tilt×3 blur 2.2 dark 100 crease |
| hard_14 | slipped through | invoice_date, invoice_date_printed | - | sep - tilt×3 blur 2.2 dark 80 fade 100 crease |
| hard_15 | correct | - | - | sep / tilt×2 blur 1.8 dark 50 fade 100 crease |
| hard_16 | correct | - | - | sep . tilt×2 blur 1.4 dark 50 fade 60 crease |
| hard_17 | caught | supplier_name, supplier_gstin, buyer_gstin, igst, total | fields | sep . tilt×2 blur 2.2 dark 50 fade 100 crease |
| hard_18 | caught | buyer_gstin, invoice_date_printed, rate, cgst, sgst | buyer | sep . tilt×2 blur 2.2 dark 50 fade 60 |
| hard_19 | correct | - | - | sep / tilt×2 blur 1.4 dark 50 fade 60 crease |
| hard_20 | correct | - | - | sep / tilt×2 blur 1.8 dark 100 fade 60 crease |
| hard_21 | correct | - | - | sep / tilt×3 blur 1.8 dark 100 fade 130 crease |
| hard_22 | correct | - | - | sep . tilt×2 blur 1.8 dark 50 fade 130 |
| hard_23 | correct | - | - | sep / tilt×2 blur 1.8 dark 80 fade 100 crease |
| hard_24 | correct | - | - | sep / tilt×2 blur 1.8 dark 50 crease |
| hard_25 | slipped through | buyer_gstin | - | sep / tilt×3 blur 2.2 dark 50 fade 60 crease |
| hard_26 | correct | - | - | sep . tilt×3 blur 1.8 dark 100 fade 100 crease |
| hard_27 | caught | supplier_gstin | gstin | sep - tilt×3 blur 1.4 dark 50 crease |
| hard_28 | correct | - | - | sep - tilt×2 blur 1.4 dark 80 fade 60 crease |
| hard_29 | correct | - | - | sep . tilt×2 blur 1.4 dark 100 fade 60 crease |
| hard_30 | correct | - | - | sep / tilt×2 blur 1.8 dark 50 crease |
| hard_31 | correct | - | - | sep . tilt×2 blur 1.8 dark 80 |
| hard_32 | correct | - | - | sep - tilt×2 blur 1.8 dark 100 crease |
| hard_33 | false alarm | - | fields | sep . tilt×3 blur 2.2 dark 50 fade 60 crease |
| hard_34 | slipped through | invoice_date, invoice_date_printed | - | sep - tilt×2 blur 2.2 dark 50 fade 130 |
| hard_35 | correct | - | - | sep / tilt×3 blur 1.8 dark 50 crease |
| hard_36 | correct | - | - | sep - tilt×3 blur 1.8 dark 80 fade 130 crease |
| hard_37 | correct | - | - | sep / tilt×2 blur 2.2 dark 80 fade 60 crease |
| hard_38 | correct | - | - | sep - tilt×3 blur 1.8 dark 100 |
| hard_39 | correct | - | - | sep . tilt×2 blur 1.8 dark 100 fade 130 crease |
| hard_40 | correct | - | - | sep - tilt×2 blur 1.4 dark 50 fade 130 |
