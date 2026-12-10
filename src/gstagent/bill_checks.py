"""The bill review's checklist: every check on a bill photo with pass, fail, check or can't tell.

The validator (`validate.py`) decides the reading checks and stops at the first one that blocks; this module only
lists them, in its order, and says "can't tell" for a check that never ran. Three more come from rule cards: the
HSN's digits, whether an e-way bill was needed, and whether the rate is a usual one. "check" means nothing is wrong
on the bill, but someone should look (an e-way bill number to ask for, a rate to confirm).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from gstagent import gstin
from gstagent.extract import BillRead
from gstagent.models import TaxpayerProfile
from gstagent.rules import RuleBook
from gstagent.validate import MIN_CONFIDENCE, Checked

READING = (  # the validator's checks, in the order it runs them
    ("einvoice", "E-invoice QR agrees with the photo"),
    ("fields", "Every field needed is read clearly"),
    ("date", "Date as printed agrees with the date read"),
    ("buyer", "Made out to this shop's GSTIN"),
    ("gstin", "Supplier GSTIN passes its check digit"),
    ("tax_split", "CGST + SGST or IGST fits the two states"),
    ("arithmetic", "Tax and total add up"),
)
STOPS = {"einvoice", "fields", "date", "buyer"}  # a failure here stops the read: later checks don't run


def _value(read: BillRead, k: str) -> str | None:
    r = getattr(read, k, None)
    return r.value if r is not None and r.value is not None and r.confidence >= MIN_CONFIDENCE else None


def _money(v: str | None) -> Decimal | None:
    try:
        return Decimal(v.replace(",", "").replace("₹", "").strip()) if v else None
    except InvalidOperation:
        return None


def _row(check: str, label: str, result: str, why: str, rule: str | None = None) -> dict:
    return {"check": check, "label": label, "result": result, "why": why, "rule": rule}


def checklist(read: BillRead, checked: Checked, profile: TaxpayerProfile, rules: RuleBook,
              duplicate: bool | None) -> list[dict]:
    """`duplicate`: the matcher found this bill already in the books (None: it never reached the matcher)."""
    failed = {t.detail["check"]: t.detail["reason"] for t in checked.resnap}
    out, stopped = [], None
    for check, label in READING:
        if check == "einvoice" and checked.einvoice is None and "einvoice" not in failed:
            continue  # no QR on this bill: nothing to compare
        if stopped:
            out.append(_row(check, label, "cant_tell", f"Not checked: {stopped}"))
        elif check in failed:
            out.append(_row(check, label, "fail", failed[check]))
            if check in STOPS:
                stopped = "an earlier check stopped the read."
        elif check == "date" and not _value(read, "invoice_date_printed"):
            out.append(_row(check, label, "cant_tell", "The date as printed was not read separately."))
        elif check == "buyer" and not _value(read, "buyer_gstin"):
            out.append(_row(check, label, "cant_tell", "The buyer's GSTIN was not read clearly."))
        elif check == "tax_split" and "gstin" in failed:
            out.append(_row(check, label, "cant_tell", "Needs the supplier's state, from a GSTIN that passes its check."))
        else:
            out.append(_row(check, label, "pass", "Passed."))

    try:
        on = checked.bill.invoice_date if checked.bill else date.fromisoformat(_value(read, "invoice_date") or "")
    except ValueError:
        on = date.today()  # no readable date: today's rule versions
    out.append(_row("duplicate", "Not already in the books", "cant_tell" if duplicate is None else "fail" if duplicate
                    else "pass", "Not checked: the bill's numbers did not pass the checks above." if duplicate is None
                    else "The same bill is already in the books or was sent before." if duplicate else "Passed."))
    hsn = _value(read, "hsn")
    if hsn:
        r = rules.evaluate("gst.hsn_digits", on, hsn=hsn)
        out.append(_row("hsn", "HSN code has enough digits", "pass" if r.value["ok"] else "fail", r.explanation,
                        f"{r.rule_id}@{r.version}"))
    else:
        out.append(_row("hsn", "HSN code has enough digits", "cant_tell", "No HSN code read from the photo."))
    b = checked.bill
    total = _money(_value(read, "total")) or (b.taxable_value + b.igst + b.cgst + b.sgst if b else None)
    raw = b.supplier_gstin_raw if b else _value(read, "supplier_gstin")
    g = gstin.check(raw) if raw else None
    if total is None or not (g and g.valid):
        out.append(_row("eway", "E-way bill needed", "cant_tell", "Needs the bill total and a valid supplier GSTIN."))
    else:
        pos = _value(read, "place_of_supply") or profile.state_code
        r = rules.evaluate("ewb.threshold", on, value=total, inter_state=g.state_code != pos)
        out.append(_row("eway", "E-way bill needed", {"no": "pass", "yes": "check", "check_state": "check"}[r.value["needed"]],
                        r.explanation, f"{r.rule_id}@{r.version}"))
    if b:
        r = rules.evaluate("gst.rate_check", on, rate=b.rate)
        out.append(_row("rate", "GST rate is a usual rate", "pass" if r.value["category"] == "standard" else "check",
                        r.explanation, f"{r.rule_id}@{r.version}"))
    else:
        out.append(_row("rate", "GST rate is a usual rate", "cant_tell", "Not checked: the bill's numbers did not pass the checks above."))
    return out
