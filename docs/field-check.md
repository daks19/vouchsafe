# CA field check

A one-page protocol and result sheet. The team runs it with one practising CA; no code runs it. Nothing from it is
claimed (in the README, PLAN.md or the deck) until a session has been run and the sheet below is filled in.

## Before the session

1. Fill in **Right answer** for all 12 cases, agreed by the team before the CA arrives. Don't change it afterwards.
2. Keep the **Order** column as printed. Six cases are done by hand first, then with Vouchsafe; the other six are
   done with Vouchsafe first, then by hand.
3. "By hand" means the CA's usual way: the case's bill, its GSTR-2B line and the facts printed on a paper card, plus
   their own tools. "With Vouchsafe" means the offline dashboard (`uv run python -m gstagent.dashboard`), with that case open.
4. Time each case with a phone stopwatch, from the moment the CA starts reading to their final answer.

## The 12 cases (offline sample practice)

| # | Case | Client | Order |
|---|------|--------|-------|
| 1 | W1 Chamundi Packaging CP/7781: on the portal, no bill | Sri Lakshmi Agro Traders | Hand first |
| 2 | W1 Mirzapur Board Mills MBM/4311: on the portal, no bill | Kaveri Textiles | Vouchsafe first |
| 3 | W1 Dewas Tools Agency DTA/4212: on the portal, no bill | Shree Balaji Hardware | Hand first |
| 4 | W2 Tumkur Steel Works TSW/1489: amounts differ | Sri Lakshmi Agro Traders | Vouchsafe first |
| 5 | W2 Udupi Logistics UL/131: supplier has not reported it | Sri Lakshmi Agro Traders | Hand first |
| 6 | W2 Kongu Packing Materials KPM/1210: amounts differ | Kaveri Textiles | Vouchsafe first |
| 7 | W3 Chamundi Packaging: registration cancelled from a past date | Sri Lakshmi Agro Traders | Hand first |
| 8 | W3 the cancelled supplier | Shree Balaji Hardware | Vouchsafe first |
| 9 | W3 the cancelled supplier | Yamuna Steel Traders | Vouchsafe first |
| 10 | W4 Hassan Fertilisers HF/CN/07: credit note, in the register | Sri Lakshmi Agro Traders | Hand first |
| 11 | W4 Nandi Hardware NH/CN/12: credit note, not in the register | Sri Lakshmi Agro Traders | Vouchsafe first |
| 12 | W4 Ichalkaranji Castings IC/CN/7210: credit note | Charminar Bangles | Hand first |

## Result sheet

| # | Right answer (agreed before) | CA's answer by hand | Minutes by hand | CA's answer with Vouchsafe | Minutes with Vouchsafe | Overrode Vouchsafe? Why | Unresolved |
|---|---|---|---|---|---|---|---|
| 1 | | | | | | | |
| 2 | | | | | | | |
| 3 | | | | | | | |
| 4 | | | | | | | |
| 5 | | | | | | | |
| 6 | | | | | | | |
| 7 | | | | | | | |
| 8 | | | | | | | |
| 9 | | | | | | | |
| 10 | | | | | | | |
| 11 | | | | | | | |
| 12 | | | | | | | |

## Summary (report every row, good or bad)

| | By hand | With Vouchsafe |
|---|---|---|
| Right answers | __ of 12 | __ of 12 |
| Median minutes per case | | |
| Times the CA overrode Vouchsafe | | __ (each with its reason above) |
| Cases left unresolved | __ | __ |

## If the CA has under an hour

The CA reads the 12 cases on paper and writes the right outcome for each before seeing ours. Report the agreement
as __ of 12, and write out every disagreement in full.

## After the session

The result goes in PLAN.md's Progress log, then the README proof section and the deck. Name the CA only if they
agree in writing. If no CA could be reached in time, nothing is claimed.
