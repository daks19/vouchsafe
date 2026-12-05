# Bill-reading accuracy (synthetic photos)

40 fictional bill photos, 15 fields each. Models that answered: gemini gemini-3.8-flash ×18, gemini gemini-3.6-flash ×16, gemini gemini-3.5-flash-lite ×4, groq qwen/qwen3.8-27b ×2.

- **Fields read right:** 594/600 (99%); left blank as unclear: 0; read wrong: 6.
- **Bills with every field right:** 39/40 (98%).
- **Wrong reads the validators stopped:** 1; **slipped through:** 0; correct bills stopped anyway (false alarm): 0.
- **Wrong invoice dates:** 0, of which slipped past the date check: 0.
- **Silent errors** (a bill with a wrong field that nothing stopped): with Vouchsafe's checks 0/40 (0%); the same reads with no checks 1/40 (2%).

| Field | Right |
|---|---|
| supplier_name | 40/40 (100%) |
| supplier_gstin | 39/40 (98%) |
| buyer_gstin | 40/40 (100%) |
| doc_type | 40/40 (100%) |
| invoice_no | 40/40 (100%) |
| invoice_date | 40/40 (100%) |
| invoice_date_printed | 40/40 (100%) |
| place_of_supply | 39/40 (98%) |
| hsn | 40/40 (100%) |
| taxable_value | 39/40 (98%) |
| rate | 39/40 (98%) |
| igst | 39/40 (98%) |
| cgst | 40/40 (100%) |
| sgst | 40/40 (100%) |
| total | 39/40 (98%) |

| Bill | Outcome | Wrong fields | Checks that fired | Photo |
|---|---|---|---|---|
| acc_01 | correct | - | - | sep / tilt×1 blur 0.7 dark 40 |
| acc_02 | correct | - | - | sep . tilt×1 blur 0.7 dark 0 |
| acc_03 | correct | - | - | sep - tilt×2 blur 1.6 dark 0 |
| acc_04 | correct | - | - | sep - tilt×1 blur 0.7 dark 0 |
| acc_05 | correct | - | - | sep . tilt×1 blur 1.2 dark 0 |
| acc_06 | correct | - | - | sep - tilt×2 blur 0.7 dark 40 |
| acc_07 | correct | - | - | sep / tilt×1 blur 1.2 dark 70 |
| acc_08 | correct | - | - | sep - tilt×1 blur 0.7 dark 40 |
| acc_09 | correct | - | - | sep / tilt×1 blur 0.7 dark 70 |
| acc_10 | correct | - | - | sep / tilt×2 blur 1.6 dark 0 |
| acc_11 | correct | - | - | sep - tilt×2 blur 1.6 dark 40 |
| acc_12 | correct | - | - | sep . tilt×1 blur 1.6 dark 70 |
| acc_13 | caught | supplier_gstin, place_of_supply, taxable_value, rate, igst, total | fields | sep - tilt×1 blur 1.2 dark 70 |
| acc_14 | correct | - | - | sep - tilt×1 blur 1.6 dark 0 |
| acc_15 | correct | - | - | sep / tilt×1 blur 1.6 dark 40 |
| acc_16 | correct | - | - | sep - tilt×1 blur 0.7 dark 0 |
| acc_17 | correct | - | - | sep / tilt×1 blur 0.7 dark 0 |
| acc_18 | correct | - | - | sep / tilt×1 blur 0.7 dark 70 |
| acc_19 | correct | - | - | sep . tilt×1 blur 0.7 dark 40 |
| acc_20 | correct | - | - | sep - tilt×2 blur 1.6 dark 70 |
| acc_21 | correct | - | - | sep / tilt×2 blur 0.7 dark 70 |
| acc_22 | correct | - | - | sep - tilt×2 blur 0.7 dark 70 |
| acc_23 | correct | - | - | sep / tilt×2 blur 0.7 dark 0 |
| acc_24 | correct | - | - | sep . tilt×2 blur 0.7 dark 70 |
| acc_25 | correct | - | - | sep - tilt×1 blur 0.7 dark 0 |
| acc_26 | correct | - | - | sep . tilt×2 blur 1.2 dark 0 |
| acc_27 | correct | - | - | sep / tilt×2 blur 1.2 dark 0 |
| acc_28 | correct | - | - | sep / tilt×2 blur 1.2 dark 0 |
| acc_29 | correct | - | - | sep - tilt×2 blur 1.6 dark 40 |
| acc_30 | correct | - | - | sep / tilt×1 blur 0.7 dark 0 |
| acc_31 | correct | - | - | sep / tilt×2 blur 0.7 dark 70 |
| acc_32 | correct | - | - | sep . tilt×1 blur 1.6 dark 40 |
| acc_33 | correct | - | - | sep - tilt×2 blur 0.7 dark 40 |
| acc_34 | correct | - | - | sep / tilt×1 blur 1.2 dark 0 |
| acc_35 | correct | - | - | sep . tilt×2 blur 1.6 dark 70 |
| acc_36 | correct | - | - | sep . tilt×1 blur 0.7 dark 0 |
| acc_37 | correct | - | - | sep / tilt×1 blur 0.7 dark 0 |
| acc_38 | correct | - | - | sep . tilt×2 blur 1.2 dark 0 |
| acc_39 | correct | - | - | sep / tilt×2 blur 1.6 dark 0 |
| acc_40 | correct | - | - | sep . tilt×1 blur 1.2 dark 40 |
