"""The bill review's checklist: every check on a bill photo with pass, fail, check or can't tell.

The validator (`validate.py`) decides the reading checks and stops at the first one that blocks; this module only
lists them, in its order, and says "can't tell" for a check that never ran. Three more come from rule cards: the
HSN's digits, whether an e-way bill was needed, and whether the rate is a usual one. Three are plain arithmetic
on what is printed: each item row, the rows against the taxable value, and the amount in words. "check" means nothing is wrong
on the bill, but someone should look (an e-way bill number to ask for, a rate to confirm).
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from gstagent import gstin
from gstagent.extract import BillRead
from gstagent.models import TaxpayerProfile
from gstagent.rules import RuleBook, RuleError
from gstagent.rules.logic import rupees
from gstagent.validate import ARITH_TOLERANCE, MIN_CONFIDENCE, Checked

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


_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
_TENS = {w: (i + 2) * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_NUMBERS = {**{w: i for i, w in enumerate(_ONES)}, **_TENS, "fourty": 40}  # a common spelling on Indian bills
_SCALES = {"thousand": 1000, "lakh": 100000, "lakhs": 100000, "lac": 100000, "lacs": 100000, "crore": 10000000,
           "crores": 10000000}
_FILLER = {"rupees", "rupee", "rs", "inr", "and", "only"}


def words_amount(text: str) -> Decimal | None:
    """'Rupees Two Lakh Five and Fifty Paise Only' as a number; None unless every word is understood (English only)."""
    rupee_words, _, paise_words = re.sub(r"[^\w]+", " ", text.lower()).strip().partition("paise")
    parts = [rupee_words.split()]
    if "paise" in text.lower():  # "... and Eighty Paise": the number before "paise", after the last "and"
        head, sep, tail = rupee_words.rpartition(" and ")
        if not sep or paise_words.split() not in ([], ["only"]):
            return None
        parts = [head.split(), tail.split()]
    values = []
    for words in parts:
        total = group = 0
        seen = False
        for w in words:
            if w in _NUMBERS:
                group, seen = group + _NUMBERS[w], True
            elif w == "hundred" and group:
                group *= 100
            elif w in _SCALES and group:
                total, group = total + group * _SCALES[w], 0
            elif w not in _FILLER:
                return None
        if not seen:
            return None
        values.append(total + group)
    return Decimal(values[0]) + (Decimal(values[1]) / 100 if len(values) > 1 else 0)


def _item_rows(v: str | None) -> list[tuple[Decimal, Decimal, Decimal]] | None:
    """'qty|price|amount;...' as numbers; None unless every row is complete."""
    rows = []
    for row in (v or "").split(";"):
        cells = [_money(c) for c in row.split("|")]
        if len(cells) != 3 or None in cells:
            return None
        rows.append(tuple(cells))
    return rows or None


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
    out.append(_hsn_rate(read, rules, on))
    out.append(_blocked(read, rules, on))
    return out + _printed_sums(read, total)


def _hsn_rate(read: BillRead, rules: RuleBook, on: date) -> dict:
    label = "GST rate fits the HSN code"
    hsn = _value(read, "hsn")
    rates = [r for x in (_value(read, "rates") or _value(read, "rate") or "").split(",")
             if (r := _money(x.replace("%", ""))) is not None]
    if not hsn or not rates:
        return _row("hsn_rate", label, "cant_tell", "Needs an HSN code and a rate read from the photo.")
    try:
        r = rules.evaluate("gst.hsn_rate", on, hsn=hsn, rates=rates)
    except RuleError:
        return _row("hsn_rate", label, "cant_tell", "The rate table covers bills from 22-09-2025.")
    return _row("hsn_rate", label, {"yes": "pass", "no": "check", "unknown": "cant_tell"}[r.value["fits"]],
                r.explanation, f"{r.rule_id}@{r.version}")


def _blocked(read: BillRead, rules: RuleBook, on: date) -> dict:
    label = "Section 17(5) code screen · eligibility unverified"
    hsn = _value(read, "hsn")
    if not hsn:
        return _row("blocked", label, "cant_tell", "No HSN or SAC code read from the photo.")
    try:
        r = rules.evaluate("itc.blocked_17_5", on, hsn=hsn)
    except RuleError:
        return _row("blocked", label, "cant_tell", "The list covers bills from 01-02-2019.")
    return _row("blocked", label, "check" if r.value["maybe_blocked"] else "cant_tell", r.explanation, f"{r.rule_id}@{r.version}")


def _printed_sums(read: BillRead, total: Decimal | None) -> list[dict]:
    """The arithmetic a person would redo with the paper in hand. Left out for a reply recorded without these fields."""
    if read.item_lines is None and read.amount_in_words is None:
        return []
    labels = {"lines": "Each item row multiplies out", "line_total": "Item rows add up to the taxable value",
              "words": "Amount in words matches the total"}
    out = []
    rows, taxable = _item_rows(_value(read, "item_lines")), _money(_value(read, "taxable_value"))
    if rows is None:
        out += [_row(k, labels[k], "cant_tell", "The item rows were not all read clearly.") for k in ("lines", "line_total")]
    else:
        bad = next(((n, q, p, a) for n, (q, p, a) in enumerate(rows, 1) if abs(q * p - a) > ARITH_TOLERANCE), None)
        out.append(_row("lines", labels["lines"], "fail" if bad else "pass",
                        f"Row {bad[0]} reads {bad[1]} x {rupees(bad[2])}, which is {rupees(bad[1] * bad[2])}, but "
                        f"shows {rupees(bad[3])}." if bad else "Passed."))
        summed = sum(a for _, _, a in rows)
        if taxable is None:
            out.append(_row("line_total", labels["line_total"], "cant_tell", "The taxable value was not read clearly."))
        else:
            ok = abs(summed - taxable) <= ARITH_TOLERANCE
            out.append(_row("line_total", labels["line_total"], "pass" if ok else "check", "Passed." if ok else
                            f"The rows add up to {rupees(summed)}, the taxable value is {rupees(taxable)}. A discount "
                            "or freight before tax can explain it; check the paper."))
    said = words_amount(_value(read, "amount_in_words") or "")
    if said is None or total is None:
        out.append(_row("words", labels["words"], "cant_tell",
                        "No amount in words was read that can be turned into a number."))
    else:
        ok = abs(said - total) <= ARITH_TOLERANCE
        out.append(_row("words", labels["words"], "pass" if ok else "fail", "Passed." if ok else
                        f"The words say {rupees(said)}, the total in figures is {rupees(total)}."))
    return out
