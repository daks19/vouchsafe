# Legal check of rule cards (before the final demo)

Sachin, started 29 Nov 2026. Findings only: Dakshan changes the card files. A card's facts are never edited in place;
a fix means a new card version with its own window, citations and examples (AGENTS.md).

**How checked**
- **Source read:** checked today against a primary or official source, or against several write-ups that agree.
- **Commentary only:** the primary text was not available, so only secondary write-ups were compared.
- **Not re-read:** matches the rule as we know it, but the official text was not opened today. Still needs a look.

## 1. *Shaurya Alloys* (P&H HC, CWP-34296-2024, 01-10-2026)

**The judgment itself is still needed.** It is not on Indian Kanoon or in the search results, and no write-up links
to it. Next step: download the free copy from phhc.gov.in (Case Status → CWP 34296 of 2024 → judgment, 01-10-2026;
the site has a captcha, so this is done by hand). A certified copy, from the High Court copying branch, is only
needed if we want to quote it on stage as certified.

Until then, commentary agrees with `itc.evidence_pack@2`:

| Para | What the card says | What the commentary says | Fix needed |
|---|---|---|---|
| 103(vi) | Buyer bears the s.155 burden; may discharge it with material "such as" the tax invoice and proof of receipt (e-way bills, transport receipts, weighbridge slips, stock and consumption records); officer must consider it in the order | Same list and same duty on the officer. One write-up has the list in brackets with no "such as"; another says "including". Both read as examples, not a checklist | None yet. Confirm "such as" vs "including" in the judgment; the card's "examples, not a checklist" depends on it |
| 103(iv) | Relied-upon material, which may include e-way bill, vehicle, toll or banking data, must be supplied to the dealer | Same, plus alert notices, inspection reports, panchnamas and statements, "subject to any privilege lawfully claimed". One write-up says "vehicle registration" data | None. Optional: add the privilege limit to the citation |
| v1 "Guideline 6" | `itc.evidence_pack@1` cites "Guideline 6" | The guidelines are para 103(i)–(xiv); the document list is 103(vi) | None (v1 is closed on 18 Nov; v2 already cites 103(vi)) |

Other facts confirmed by several write-ups: decided 01-10-2026 by Chief Justice Ashwani Kumar Mishra and Justice
Rohit Kapoor; 424 petitions disposed of; s.16(2)(c) upheld but not to be applied mechanically. Citations seen:
[2026] LiveLaw (P&H) 582; 2026 TAXSCAN (HC) 894; 2026-VIL-1131-P&H.

## 2. The 13 cards marked `verify_before_release`

| Card | What it says | What the source says | Fix needed | How checked |
|---|---|---|---|---|
| `itc.gstr1a_flow@1` | A GSTR-1A correction lands in the original period's GSTR-2B if filed before the **14th**; the example has one filed 12 Nov reaching the October 2B | Rule 60(7)(iia) (Notification 12/2024-CT): a GSTR-1A filed between the day after last period's GSTR-1 due date and this period's **GSTR-1 due date** (11th monthly, 13th IFF/QRMP) goes to the next open GSTR-2B. The 14th is when the 2B is generated, not the cut-off | **Yes.** New version with the cut-off at the GSTR-1 due date (11th, or 13th for QRMP). The "filed 12 Nov" example should give 112026, not 102026 | Source read (rule wording via two write-ups; notification PDF not opened) |
| `gst.rate_check@2` | 28% kept as a "special rate to review" | From 01-02-2026 pan masala, cigarettes and tobacco moved from 28% to 40% (bidis to 18%) and compensation cess went to nil, replaced by extra excise duty and a health cess | **Yes.** New version from 2026-02-01: 28% becomes non-standard (needs review), like 12%. One June 2026 page still says 28% applies, so confirm the rate notification on cbic-gst.gov.in first | Source read (news and LiveLaw; CBIC notification not opened) |
| `tds.contractor@1` | s.393(1) table; ₹30,000 single, ₹1,00,000 a year; 1% / 2% / 20% without PAN; payment codes 1023 / 1024 | Rates and thresholds agree; the entry is s.393(1) Table Sl. No. 6(i). Payment codes conflict: one source gives 1023 / 1024, another 1017 | Maybe. Check the codes on the income-tax portal (TRACES / challan list); add "Sl. No. 6(i)" to the citation | Source read (several write-ups; Act text not opened) |
| `tds.deductor_gate@1` | Individual/HUF deducts only if last year's turnover was over ₹1 crore (₹50 lakh for a profession), s.393 with s.402(37) | Not found in today's search. This was the rule under the old Act (194C/194J with 44AB limits); the new-Act section numbers are unconfirmed | Not yet known. Read s.393 and s.402 in the Income-tax Act 2025 (incometaxindia.gov.in) | Not re-read |
| `ewb.number_format@2` | 12 to 14 digits for e-way bills (consolidated 10 to 11) from 01-01-2027; announced, not in force | GSTN Advisory No. 687, 04-11-2026: same digits and date. The advisory does not say what happens to December e-way bills still valid in January. GSTN put an earlier change (due 01-08-2026) on hold | None now. Re-check the portal in late December for a revised advisory | Source read |
| `itc.rule_37a@1` | Supplier's GSTR-3B not filed by 30 Sep after the FY: reverse by 30 Nov; re-avail when filed. From 2023-10-01 | Matches Rule 37A (Notification 38/2023-CT, 04-08-2023). Open: the rule's start date, 04-08-2023 or 01-10-2023 | Maybe the start date. Read the notification's commencement clause | Not re-read |
| `demand.section@2` | FY 2024-25 onwards under s.74A; FY 2017-18 to 2023-24 under s.73/74; from 2024-11-01 | Matches s.74A (Finance (No. 2) Act 2024), in force 01-11-2024 | None | Not re-read |
| `gst.filing_calendar@1` | Monthly GSTR-1 11th, GSTR-3B 20th; QRMP IFF/GSTR-1 13th, PMT-06 25th, GSTR-3B 22nd / 24th; CMP-08 18th; Group A state list | Matches the rules and QRMP notifications (82, 84, 85/2020-CT). Group A list matches; codes 25 and 26 are now one UT (26), which does no harm | None. Due dates are often extended, so check the portal each period (the card already says so) | Not re-read |
| `ewb.circular_64@1` | Minor errors (name spelling with the right GSTIN, PIN code, address, 1–2 digits of document or vehicle number, HSN at 4/6 digits) → no detention; ₹500 + ₹500 (or ₹1,000 IGST) under s.125 | Matches Circular 64/38/2018-GST, 14-09-2018, para 5(a)–(f) | None | Not re-read |
| `ewb.extension@2` | Extend from 8 hours before to 8 hours after expiry; total capped at 360 days from 01-01-2025 | Matches Rule 138(10) proviso (8 hours after), portal behaviour (8 hours before) and the GSTN advisory on the 360-day cap | None | Not re-read |
| `ewb.validity@2` | 1 day per 200 km (ODC 1 day per 20 km) from 01-01-2021; each day ends at midnight of the next day | Matches Notification 94/2020-CT and the Explanation to Rule 138(10). Validity starts at the first Part-B entry (e-way bill FAQ) | None | Not re-read |
| `itc.evidence_pack@2` | See section 1 | See section 1 | None yet; needs the judgment | Commentary only |
| `itc.evidence_pack@1` | Closed on 18 Nov; seven documents from early news reports | Superseded by v2 | None (kept so old results can be reproduced) | Commentary only |

## 3. For Dakshan, in short

1. `itc.gstr1a_flow`: the cut-off is the GSTR-1 due date (11th / 13th), not the 14th. Needs a new version.
2. `gst.rate_check`: 28% is gone from 01-02-2026 (tobacco to 40%). Needs a new version once the CBIC notification is confirmed.
3. `tds.contractor`: payment codes 1023 / 1024 vs 1017 disagree between sources. Check on the portal.
4. Everything else matches what we know. The "Not re-read" rows still need the official text opened before 27 Dec.

## 4. Official texts opened, 10 Dec 2026

| Card | Opened | Result |
|---|---|---|
| `itc.gstr1a_flow@2` | Notification 12/2024-CT (gstcouncil.gov.in): rule 60(7)(iia) | Wording matches the card's cut-off |
| `itc.rule_37a` | Notification 26/2022-CT (gstcouncil.gov.in), para 6; 12/2024-CT para 7 | Dates match. Wrong citation in v1 (it was 26/2022, not 38/2023): **v2 added**. The rule counts the year the credit was availed; the card counts the invoice's year, which only ever asks earlier |
| `gst.rate_check` | GST Council newsletter, December 2025: Notification 19/2025-CT(Rate) omits the 28% schedule from 01-02-2026 | **v3 added**; v2 closed on 31-01-2026. The notification itself not opened |
| `ewb.circular_64@1` | Circular 64/38/2018-GST (cbic-gst.gov.in) | Para 5(a)-(f) and the ₹500 + ₹500 / ₹1,000 penalty match |
| `ewb.validity@2` | CGST Rules, Part A compilation (cbic-gst.gov.in), rule 138(10) | 1 day per 200 km, 20 km for over dimensional cargo: matches |
| `gst.hsn_rate@1` (new) | Notification 9/2025-Integrated Tax (Rate), copy on courier.cbic.gov.in, Schedules I and II | 17 codes taken from it. Nil rates are not checked: the current exemption notification (10/2025) was not opened. A CA should confirm the table |

Still open:
- *Shaurya Alloys* judgment (captcha on phhc.gov.in: by hand).
- `tds.contractor` payment codes and `tds.deductor_gate`: incometaxindia.gov.in refused the automated read. Open the
  Act (s.393, s.402) and the challan code list in a browser.
- `demand.section@2`, `gst.filing_calendar@1`, `ewb.extension@2`: the official text was not opened again.
- The 57th GST Council (October 2026) recommended limiting who may stop goods in transit (FAQ on gstcouncil.gov.in).
  Check whether it has been notified before relying on `ewb.circular_64` on stage.

## Sources used

- *Shaurya Alloys* write-ups: taxguru.in (14 guidelines; "valid but cannot be mechanically invoked"), onlinetaxupdate.com,
  knnindia.co.in, caclubindia.com, thetaxcorp.in
- GSTR-1A cut-off: Notification 12/2024-CT on gstcouncil.gov.in; write-ups on cleartax.in and octagst.com
- Tobacco to 40%: livelaw.in (New RSP-based valuation, 40% from 01-02-2026); newsonair.gov.in; indiafilings.com (conflicting)
- E-way bill numbers: GSTN Advisory No. 687 (copy on caalley.com); taxscan.in
- Contractor TDS: incometaxindia.gov.in (s.393 pages); taxguru.in; blog.tdsman.com
