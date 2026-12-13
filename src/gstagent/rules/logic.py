"""Behaviour for each rule card. Parameters come from the card, never hardcoded here.

Each function takes (card, inputs) and returns (value_dict, explanation).
Explanations are plain language and only contain numbers computed here.
"""

from __future__ import annotations

import calendar
import math
import re
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any

from gstagent.rules.engine import RuleCard, rule


def D(x: Any) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(str(x))


def as_date(x: Any) -> date:
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    return date.fromisoformat(str(x))


def as_dt(x: Any) -> datetime:
    if isinstance(x, datetime):
        return x
    return datetime.fromisoformat(str(x))


def rupees(x: Decimal) -> str:
    """Indian digit grouping: 1234567.5 -> ₹12,34,567.50"""
    q = x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if q < 0 else ""
    whole, frac = f"{abs(q):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"{sign}₹{whole}" + ("" if frac == "00" else f".{frac}")


@lru_cache(maxsize=1)
def _rulebook():
    """The loaded cards, for rules that read another card (e.g. 16(4) uses the filing calendar)."""
    from gstagent.rules.engine import RuleBook

    return RuleBook.load()


def _next_month(d: date, day: int) -> date:
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return date(y, m, day)


# --------------------------------------------------------------------------- GST

@rule("gst.filing_calendar")
def filing_calendar(card: RuleCard, i: dict) -> tuple[dict, str]:
    p = card.params
    scheme, state = i["scheme"], str(i["state_code"]).zfill(2)
    mm, yyyy = int(str(i["period"])[:2]), int(str(i["period"])[2:])
    period_start = date(yyyy, mm, 1)
    out = {"gstr1_or_iff": None, "gstr1_optional": False, "gstr3b": None, "pmt06": None, "cmp08": None}
    quarter_end = mm in (3, 6, 9, 12)

    if scheme == "regular_monthly":
        out["gstr1_or_iff"] = _next_month(period_start, p["monthly"]["gstr1_day"])
        out["gstr3b"] = _next_month(period_start, p["monthly"]["gstr3b_day"])
        msg = f"Monthly filer: GSTR-1 by {out['gstr1_or_iff']}, GSTR-3B by {out['gstr3b']}."
    elif scheme == "regular_qrmp":
        q = p["qrmp"]
        out["gstr1_or_iff"] = _next_month(period_start, q["iff_or_gstr1_day"])
        if quarter_end:
            day = q["gstr3b_day_group_a"] if state in q["group_a_states"] else q["gstr3b_day_group_b"]
            out["gstr3b"] = _next_month(period_start, day)
            msg = f"QRMP quarter-end month: GSTR-1 by {out['gstr1_or_iff']}, GSTR-3B by {out['gstr3b']}."
        else:
            out["gstr1_optional"] = True
            out["pmt06"] = _next_month(period_start, q["pmt06_day"])
            msg = (f"QRMP first/second month: IFF is optional (by {out['gstr1_or_iff']}); "
                   f"pay tax via PMT-06 by {out['pmt06']}.")
    elif scheme == "composition":
        if quarter_end:
            out["cmp08"] = _next_month(period_start, p["composition"]["cmp08_day"])
            msg = f"Composition: CMP-08 for the quarter by {out['cmp08']}. No ITC, no IMS actions."
        else:
            msg = "Composition: nothing due for this month; CMP-08 is quarterly. No ITC, no IMS actions."
    else:
        raise ValueError(f"unknown scheme {scheme}")
    return out, msg


@rule("ims.treatment")
def ims_treatment(card: RuleCard, i: dict) -> tuple[dict, str]:
    p = card.params
    doc, action = i["doc_type"], i["action"]
    boe = bool(i.get("is_bill_of_entry", False))

    if i.get("reverse_charge"):
        return ({"allowed": False, "in_ims": False, "flows_to_2b": True},
                "Reverse-charge records are not in IMS; they flow into GSTR-2B directly, so no IMS action "
                "(Accept, Reject or Pending) is possible. Ask the CA how to treat it.")
    if boe and not p["boe_in_ims"]:
        return {"allowed": False, "flows_to_2b": None}, "Bills of Entry are not in IMS for this period."
    if boe and action == "REJECTED":
        return {"allowed": False, "flows_to_2b": None}, "Bills of Entry can only be Accepted or kept Pending."
    if doc == "CRN" and action == "PENDING" and not p["credit_note_pending_allowed"]:
        return {"allowed": False, "flows_to_2b": None}, "Credit notes cannot be kept Pending in this period."

    if action in ("NO_ACTION", "ACCEPTED"):
        note = ("No action: the record is deemed accepted when GSTR-2B is generated and flows into it."
                if action == "NO_ACTION" else "Accepted: the record flows into GSTR-2B.")
        if doc == "CRN" and p["credit_note_reduction_choice"]:
            note += " On accepting a credit note the buyer declares how much ITC to reduce (remark needed if less than full)."
        return {"allowed": True, "flows_to_2b": True}, note
    if action == "REJECTED":
        return {"allowed": True, "flows_to_2b": False}, "Rejected: kept out of GSTR-2B ITC. Recommend Reject only after CA review."
    if action == "PENDING":
        if doc == "CRN":
            return ({"allowed": True, "flows_to_2b": False},
                    "Pending: the credit note is kept out of this GSTR-2B for one tax period.")
        return ({"allowed": True, "flows_to_2b": False},
                "Pending: kept out of GSTR-2B and GSTR-3B. It is not deemed accepted later; it stays Pending "
                "until someone accepts or rejects it, or the Section 16(4) time limit is reached.")
    raise ValueError(f"unknown action {action}")


CREDIT_TAKEN = "credit taken on the original bill"
AGREED_BEFORE = "discount agreed before the sale"


@rule("itc.credit_note")
def itc_credit_note(card: RuleCard, i: dict) -> tuple[dict, str]:
    """What the owner's answer about a credit note points to. Never a decision: the CA confirms `check` first."""
    prior, why = card.params["prior_agreement_needed"], i["reason"]
    check = [CREDIT_TAKEN]
    if why == "returned" or (why == "discount" and not prior):
        msg = "The credit note reduces your input credit: the supplier's tax goes down only once you reverse it."
        return {"reduce": "full", "prior_agreement_needed": prior, "check": check}, msg
    if why == "discount":
        check.append(AGREED_BEFORE)
        return ({"reduce": "ca_check", "prior_agreement_needed": prior, "check": check},
                "A discount carries GST only if it was agreed before or at the time of the sale; the CA checks.")
    return ({"reduce": "none_yet", "prior_agreement_needed": prior, "check": check},
            "Nobody knows yet what the credit note is for, so nothing is reduced until the CA decides.")


@rule("gst.rate_check")
def rate_check(card: RuleCard, i: dict) -> tuple[dict, str]:
    rate = D(i["rate"])
    standard = {D(r) for r in card.params["standard"]}
    special = {D(r) for r in card.params.get("special", [])}
    window = f"for supplies on or after {card.effective_from}" + (
        f" and up to {card.effective_to}" if card.effective_to else "")
    if rate in standard:
        return {"category": "standard"}, f"{rate}% is a standard rate {window}."
    if rate in special:
        return {"category": "special_review"}, f"{rate}% is a special rate {window}; check the HSN qualifies."
    return {"category": "non_standard_review"}, (
        f"{rate}% is not a standard rate {window}. Flag for review; do not reject automatically.")


@rule("gst.hsn_rate")
def hsn_rate(card: RuleCard, i: dict) -> tuple[dict, str]:
    table, rates = card.params["rates"], {D(r) for r in i["rates"]}
    if not rates or D("0") in rates:
        return {"fits": "unknown"}, "A nil rate is not checked against the HSN code."
    listed, unlisted = {}, []
    for code in re.findall(r"\d+", str(i["hsn"])):
        key = next((code[:n] for n in (8, 6, 4) if len(code) >= n and code[:n] in table), None)
        if key is None:
            unlisted.append(code)
        else:
            listed[code] = {D(r) for r in table[key]}
    said = " and ".join(f"{r}%" for r in sorted(rates))
    for code, allowed in listed.items():
        if not allowed & rates:
            return {"fits": "no"}, (f"HSN {code} is listed at {' or '.join(f'{r}%' for r in sorted(allowed))}, but the "
                                    f"bill charges {said}. Check the code and the rate on the paper.")
    if unlisted or not listed:
        return {"fits": "unknown"}, f"HSN {', '.join(unlisted) or 'code'} is not in the checked table."
    if extra := rates - set().union(*listed.values()):
        return {"fits": "no"}, (f"The bill charges {' and '.join(f'{r}%' for r in sorted(extra))}, which none of its "
                                "HSN codes is listed at. Check the paper.")
    return {"fits": "yes"}, f"{said} is a listed rate for the HSN on the bill."


@rule("itc.time_limit_16_4")
def itc_time_limit(card: RuleCard, i: dict) -> tuple[dict, str]:
    inv, today = as_date(i["invoice_date"]), as_date(i["check_date"])
    fy_end_year = inv.year + 1 if inv.month >= 4 else inv.year
    dl = card.params["deadline"]
    deadline = date(fy_end_year, dl["month"], dl["day"])
    annual = i.get("annual_return_filed_on")
    cut = annual is not None and as_date(annual) < deadline
    if cut:
        deadline = as_date(annual)
    days_left = (deadline - today).days
    expired = days_left < 0
    if cut:
        why = f"ITC on this invoice had to be claimed by {deadline}, when the annual return was filed (earlier than 30 November). "
    elif annual is None:
        why = (f"ITC on this invoice must be claimed by {deadline}, or by the date the annual return is filed if that "
               f"comes first. ")
    else:
        why = f"ITC on this invoice must be claimed by {deadline}. "
    msg = why + ("The deadline has passed." if expired else f"{days_left} days left.")
    out = {"deadline": deadline, "days_left": days_left, "expired": expired, "cut_by_annual_return": cut,
           "last_return_period": None, "claim_by": None, "claim_by_passed": None}

    scheme = i.get("filing_scheme")
    if scheme is None:
        return out, msg
    if scheme == "composition":
        return out, msg + " A composition taxpayer cannot claim ITC at all."

    # ITC is claimed in a GSTR-3B, and a period's GSTR-3B can only be filed after the period ends.
    # So the last return that can carry the claim is for the period ending before the deadline's month.
    last_month = date(deadline.year, deadline.month, 1) - timedelta(days=1)
    if scheme == "regular_qrmp":
        qe = (last_month.month // 3) * 3                     # last quarter-end month at or before it
        last_period = date(last_month.year, qe, 1) if qe else date(last_month.year - 1, 12, 1)
        label = f"GSTR-3B for the quarter ending {last_period:%b %Y}"
    elif scheme == "regular_monthly":
        last_period = last_month.replace(day=1)
        label = f"GSTR-3B for {last_period:%b %Y}"
    else:
        raise ValueError(f"unknown filing_scheme {scheme}")

    period = f"{last_period:%m%Y}"
    cal_card = _rulebook().get("gst.filing_calendar", last_period)
    cal, _ = filing_calendar(cal_card, {"scheme": scheme, "state_code": i.get("state_code", "29"), "period": period})
    claim_by = min(cal["gstr3b"], deadline)
    passed = today > claim_by
    out.update(last_return_period=period, claim_by=claim_by, claim_by_passed=passed)

    msg += (f" In practice the last return that can carry this claim is the {label}, due {claim_by}"
            + (" (cut short by the deadline)." if claim_by < cal["gstr3b"] else "."))
    if scheme == "regular_qrmp":
        msg += " The next quarter's return is due after the deadline, so it is too late."
    if passed and not expired:
        msg += (f" That due date has passed: if the {label} is not filed yet, file it with this claim before "
                f"{deadline} (late fee and interest apply). If it was filed without the claim, no later return "
                "can carry it; ask the CA.")
    return out, msg


@rule("gst.tax_split")
def tax_split(card: RuleCard, i: dict) -> tuple[dict, str]:
    tol = D(card.params["tolerance"])
    igst, cgst, sgst = D(i["igst"]), D(i["cgst"]), D(i["sgst"])
    sup, pos = str(i["supplier_state"]), str(i["place_of_supply"])
    if sup == pos:
        ok = igst == 0 and abs(cgst - sgst) <= tol
        why = (f"Supplier and place of supply are both in state {sup}: intra-State, so CGST and SGST in equal halves"
               + ("." if ok else f", but the bill shows IGST {rupees(igst)}, CGST {rupees(cgst)}, SGST {rupees(sgst)}."))
        return {"kind": "intra", "ok": ok}, why
    ok = cgst == 0 and sgst == 0
    why = (f"Supplier in state {sup}, place of supply {pos}: inter-State, so IGST only"
           + ("." if ok else f", but the bill shows CGST {rupees(cgst)} and SGST {rupees(sgst)}."))
    return {"kind": "inter", "ok": ok}, why


@rule("itc.supplier_reported")
def itc_supplier_reported(card: RuleCard, i: dict) -> tuple[dict, str]:
    tax = D(i["tax"])
    in_2b, itcavl = bool(i["in_2b"]), i.get("itcavl", "Y")
    restricted = card.params.get("check_s38_restriction", False) and bool(i.get("restricted_s38", False))
    if in_2b and itcavl == "Y" and not restricted:
        return ({"itc_claimable_now": True, "itc_at_risk": Decimal("0")},
                "Supplier has reported this invoice; ITC shows in GSTR-2B. This shows the supplier reported it, "
                "not that he paid the tax.")
    if not in_2b:
        why = "supplier has not reported it in GSTR-1/IFF"
    elif restricted:
        why = "the ITC communicated in GSTR-2B is restricted under Section 38 (Section 16(2)(ba))"
    else:
        why = "GSTR-2B marks ITC as not available"
    return ({"itc_claimable_now": False, "itc_at_risk": tax},
            f"{rupees(tax)} of ITC is at risk: {why}.")


@rule("itc.amount_mismatch")
def itc_amount_mismatch(card: RuleCard, i: dict) -> tuple[dict, str]:
    book, filed = D(i["book_tax"]), D(i["gstr2b_tax"])
    claim, held = min(book, filed), max(book - filed, Decimal("0"))
    return ({"claim_as_filed": claim, "held": held},
            f"GSTR-2B shows {rupees(filed)} against {rupees(book)} on the bill: {rupees(claim)} can be claimed as filed"
            + (f", {rupees(held)} waits for the supplier's correction." if held else "."))


@rule("itc.gstr1a_flow")
def itc_gstr1a_flow(card: RuleCard, i: dict) -> tuple[dict, str]:
    filed = as_date(i["gstr1a_filed_on"])
    orig = str(i["original_period"])
    orig_start = date(int(orig[2:]), int(orig[:2]), 1)
    gen_day = card.params["gstr2b_generation_day"]
    if "gstr1_due_day" in card.params:  # v2+: Rule 60(7)(iia) cuts off at the supplier's GSTR-1 due date
        due = card.params["gstr1_due_day"][i.get("supplier_files", "monthly")]  # unknown: monthly, never too early
        month = filed.replace(day=1)
        period_start = (month - timedelta(days=1)).replace(day=1) if filed.day <= due else month
        gen = _next_month(period_start, gen_day)
    else:  # v1: the next GSTR-2B generated after it is filed
        gen = date(filed.year, filed.month, gen_day)
        if filed >= gen:
            gen = _next_month(gen, gen_day)
    p_end = gen.replace(day=1) - timedelta(days=1)
    period = f"{p_end:%m%Y}"
    later = p_end.replace(day=1) > orig_start
    msg = ("The supplier's corrected record shows in IMS as soon as it is saved in GSTR-1A, so it can be "
           f"matched now. Its ITC flows into the GSTR-2B for {p_end:%b %Y}, generated on {gen}"
           + (f", not the {orig_start:%b %Y} GSTR-2B. Claim it in that later period's return." if later else "."))
    return ({"in_ims_now": True, "itc_2b_period": period, "itc_2b_available_on": gen,
             "later_than_original_period": later}, msg)


@rule("itc.evidence_pack")
def itc_evidence_pack(card: RuleCard, i: dict) -> tuple[dict, str]:
    p = card.params
    docs: dict[str, str] = p["documents"]
    other: dict[str, str] = p.get("other_proof", {})  # v2+: proof outside the judgment's list
    present = set(i.get("present", []))
    unknown = present - docs.keys() - other.keys()
    if unknown:
        raise ValueError(f"unknown document keys {sorted(unknown)}")
    missing = [k for k in docs if k not in present]
    binding = str(i.get("state_code", "")).zfill(2) in p["binding_state_codes"]
    where = (" Shaurya Alloys binds in Punjab, Haryana and Chandigarh." if binding else
             " Shaurya Alloys is a Punjab and Haryana High Court ruling: persuasive here, not binding.")
    tail = " The pack helps the CA show the purchase was genuine; it does not guarantee the credit."
    if not other:  # v1 wording, kept so old packs read the same
        msg = f"{len(docs) - len(missing)} of {len(docs)} documents in the pack."
        if missing:
            msg += " Missing: " + "; ".join(docs[k] for k in missing) + "."
        return ({"present_count": len(docs) - len(missing), "total": len(docs), "missing": missing,
                 "complete": not missing, "binding": binding, "guarantees_outcome": False}, msg + where + tail)
    names = {**docs, **other}
    other_missing = [k for k in other if k not in present]
    msg = "In the pack: " + ("; ".join(names[k] for k in names if k in present) or "nothing yet") + "."
    if missing:
        msg += (" The judgment (para 103(vi)) also names, not found yet: " + "; ".join(docs[k] for k in missing)
                + ". Its list is examples (\"such as\"), not a checklist: the CA judges whether the proof is enough.")
    if other_missing:
        msg += " Also worth having: " + "; ".join(other[k] for k in other_missing) + "."
    return ({"not_found": missing, "other_missing": other_missing, "missing": missing + other_missing,
             "complete": not missing, "binding": binding, "guarantees_outcome": False}, msg + where + tail)


def _fy_end_year(d: date) -> int:
    return d.year + 1 if d.month >= 4 else d.year


@rule("itc.rule_37a")
def itc_rule_37a(card: RuleCard, i: dict) -> tuple[dict, str]:
    p = card.params
    inv, today = as_date(i["invoice_date"]), as_date(i["check_date"])
    fy_end = _fy_end_year(inv)
    cutoff = date(fy_end, p["supplier_cutoff"]["month"], p["supplier_cutoff"]["day"])
    reverse_by = date(fy_end, p["reverse_by"]["month"], p["reverse_by"]["day"])
    filed = bool(i["supplier_3b_filed_by_cutoff"])
    days_left = (reverse_by - today).days
    out = {"reversal_required": False, "supplier_cutoff": cutoff, "reverse_by": reverse_by, "days_left": days_left}
    note = " A filed GSTR-3B is filing status, not proof that the tax on this invoice was paid."
    if filed:
        return out, f"The supplier filed GSTR-3B for that period by {cutoff}: no Rule 37A reversal." + note
    if today <= cutoff:
        return out, (f"The supplier has not yet filed GSTR-3B for that period. If it is still missing on {cutoff}, "
                     f"the ITC must be reversed by {reverse_by}.") + note
    out["reversal_required"] = True
    when = "The date has passed." if days_left < 0 else f"{days_left} days left."
    return out, (f"The supplier had not filed GSTR-3B for that period by {cutoff}, so the ITC must be reversed by "
                 f"{reverse_by}; it can be re-availed once the supplier files. {when} Confirm with the CA.") + note


@rule("demand.section")
def demand_section(card: RuleCard, i: dict) -> tuple[dict, str]:
    fy = int(i["fy_start_year"])
    first_74a = card.params.get("s74a_from_fy")
    label = f"FY {fy}-{str(fy + 1)[-2:]}"
    if first_74a is not None and fy >= int(first_74a):
        return {"section": "74A"}, f"A demand for {label} falls under Section 74A. Time limits and penalties are for the CA."
    return {"section": "73/74"}, (f"A demand for {label} falls under Section 73 (or 74 if fraud is alleged). "
                                  f"Time limits and penalties are for the CA.")


@rule("gst.drc01c_trigger")
def drc01c_trigger(card: RuleCard, i: dict) -> tuple[dict, str]:
    itc_3b, itc_2b = D(i["itc_3b"]), D(i["itc_2b"])
    excess = itc_3b - itc_2b
    amt, pct = D(card.params["amount_threshold"]), D(card.params["percent_threshold"])
    excess_pct = (excess * 100 / itc_2b).quantize(Decimal("0.01")) if itc_2b > 0 else None
    trigger = excess > amt and (excess_pct is None or excess_pct > pct)
    msg = (f"ITC claimed exceeds GSTR-2B by {rupees(max(excess, Decimal('0')))}"
           + (f" ({excess_pct}%)" if excess_pct is not None and excess > 0 else "")
           + (". This would cross the DRC-01C trigger; prepare the explanation now."
              if trigger else f". Below the DRC-01C trigger (more than {rupees(amt)} and more than {pct}%)."))
    return {"would_trigger": trigger, "excess": excess, "excess_pct": excess_pct}, msg


# ------------------------------------------------------------------- E-way bill

@rule("ewb.number_format")
def ewb_number_format(card: RuleCard, i: dict) -> tuple[dict, str]:
    digits = card.params["digits"]
    no = str(i["ewb_no"]).strip()
    ok = no.isdigit() and len(no) == digits
    return ({"valid_format": ok, "expected_digits": digits},
            f"E-way bills generated in this period have {digits}-digit numbers; "
            + ("format ok." if ok else f"'{no}' does not match."))


@rule("ewb.validity")
def ewb_validity(card: RuleCard, i: dict) -> tuple[dict, str]:
    start = as_dt(i["validity_start_at"])
    km = D(i["distance_km"])
    per_day = D(card.params["odc_km_per_day"] if i.get("odc") else card.params["km_per_day"])
    days = max(1, math.ceil(km / per_day))
    # Each day expires at midnight of the day following the start date.
    valid_through = start.date() + timedelta(days=days)
    expires_at = datetime.combine(valid_through + timedelta(days=1), time(0, 0))
    return ({"days": days, "valid_through_date": valid_through, "expires_at": expires_at},
            f"{km} km at {per_day} km per day gives {days} day(s); valid until midnight ending {valid_through}.")


@rule("ewb.extension")
def ewb_extension(card: RuleCard, i: dict) -> tuple[dict, str]:
    p = card.params
    expires, now = as_dt(i["expires_at"]), as_dt(i["now"])
    opens = expires - timedelta(hours=p["hours_before_expiry"])
    closes = expires + timedelta(hours=p["hours_after_expiry"])
    in_window = opens <= now <= closes
    reasons = []
    if not in_window:
        reasons.append("outside the extension window")
    cap = p.get("max_total_days")
    if cap and i.get("original_generated_at"):
        if (now - as_dt(i["original_generated_at"])).days > cap:
            reasons.append(f"total validity would exceed the {cap}-day cap")
    ok = not reasons
    msg = (f"Extension window: {opens:%d-%m-%Y %H:%M} to {closes:%d-%m-%Y %H:%M}. "
           + ("Extension possible now." if ok else "Cannot extend: " + "; ".join(reasons) + "."))
    return {"can_extend": ok, "window_opens": opens, "window_closes": closes}, msg


@rule("ewb.doc_age")
def ewb_doc_age(card: RuleCard, i: dict) -> tuple[dict, str]:
    age = (as_date(i["generate_on"]) - as_date(i["doc_date"])).days
    limit = card.params["max_doc_age_days"]
    ok = age <= limit
    return ({"allowed": ok, "age_days": age},
            f"Document is {age} days old; " + ("e-way bill can be generated." if ok
             else f"e-way bills cannot be generated for documents older than {limit} days."))


@rule("ewb.threshold")
def ewb_threshold(card: RuleCard, i: dict) -> tuple[dict, str]:
    value, limit = D(i["value"]), D(card.params["limit"])
    if value <= limit:
        return {"needed": "no"}, f"Value {rupees(value)} is not over {rupees(limit)}: no e-way bill needed."
    if i["inter_state"]:
        return {"needed": "yes"}, (f"Value {rupees(value)} is over {rupees(limit)} and the goods cross a state border: "
                                   "the supplier needed an e-way bill. Ask for its number.")
    return {"needed": "check_state"}, (f"Value {rupees(value)} is over {rupees(limit)}, within one state: an e-way bill "
                                       "was needed unless this state set a higher limit. Check the state's limit.")


@rule("gst.hsn_digits")
def gst_hsn_digits(card: RuleCard, i: dict) -> tuple[dict, str]:
    codes = [c for c in re.split(r"[,\s/]+", str(i["hsn"])) if c]
    short = [c for c in codes if not (c.isdigit() and len(c) >= card.params["min_digits"])]
    if short:
        return {"ok": False}, (f"HSN {', '.join(short)} is shorter than {card.params['min_digits']} digits; a B2B invoice "
                               f"needs at least {card.params['min_digits']}.")
    return {"ok": True}, (f"HSN {', '.join(codes)} has at least {card.params['min_digits']} digits (a supplier with "
                          f"turnover over {rupees(D(card.params['large_turnover']))} needs {card.params['large_min_digits']}).")


def _char_diff(a: str, b: str) -> int:
    a, b = a.replace(" ", "").replace("-", "").upper(), b.replace(" ", "").replace("-", "").upper()
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b))
    prev = list(range(len(b) + 1))  # Levenshtein
    for ca in a:
        cur = [prev[0] + 1]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


@rule("ewb.circular_64")
def ewb_circular_64(card: RuleCard, i: dict) -> tuple[dict, str]:
    if not (i.get("invoice_present") and i.get("ewb_present")):
        return ({"covered": False, "paras": []},
                "Circular 64 only helps when the goods carry both an invoice and an e-way bill.")
    paras, uncovered = [], []
    for field, para in (("vehicle_no", "5(f)"), ("doc_no", "5(d)")):
        ewb_v, real_v = i.get(f"{field}_ewb"), i.get(f"{field}_actual")
        if ewb_v and real_v:
            n = _char_diff(str(ewb_v), str(real_v))
            if 0 < n <= card.params["max_char_errors"]:
                paras.append(para)
            elif n > card.params["max_char_errors"]:
                uncovered.append(f"{field} differs by {n} characters")
    for flag, para in (("name_spelling_error_gstin_correct", "5(a)"),
                       ("pin_error_address_correct", "5(b)"),
                       ("address_error_locality_correct", "5(c)"),
                       ("hsn_error_first2_and_rate_correct", "5(e)")):
        if i.get(flag):
            paras.append(para)
    covered = bool(paras) and not uncovered
    if covered:
        pen = card.params["penalty_s125"]
        msg = (f"Minor error(s) under Circular 64/38/2018-GST para {', '.join(paras)}: Section 129 "
               f"proceedings may not be initiated; penalty under Section 125 of {rupees(D(pen['cgst']))} CGST + "
               f"{rupees(D(pen['sgst']))} SGST (or {rupees(D(pen['igst']))} IGST). Draft for professional review.")
    else:
        msg = "Not covered by Circular 64" + (f": {'; '.join(uncovered)}" if uncovered else "") + ". Escalate to a professional."
    return {"covered": covered, "paras": paras}, msg


# -------------------------------------------------------------------------- TDS

@rule("tds.deductor_gate")
def tds_deductor_gate(card: RuleCard, i: dict) -> tuple[dict, str]:
    p = card.params
    holder = i["holder_type"]
    if holder not in ("individual", "huf"):
        return ({"must_deduct": True, "cliff_warning": False},
                f"A {holder} must deduct TDS on contractor and professional payments.")
    kind = i.get("income_kind", "business")
    limit = D(p["turnover_limit_business"] if kind == "business" else p["receipts_limit_profession"])
    prior = D(i["prior_year_turnover"])
    must = prior > limit
    projected = D(i.get("current_year_projection", 0))
    warn = (not must) and projected > limit * D(p["cliff_warning_fraction"])
    if must:
        msg = f"Last year's {kind} turnover of {rupees(prior)} is above {rupees(limit)}: TDS deduction applies this year."
    else:
        msg = f"Last year's {kind} turnover of {rupees(prior)} is within {rupees(limit)}: no contractor or professional TDS to deduct this year."
        if warn:
            msg += f" This year is projected at {rupees(projected)}; crossing {rupees(limit)} makes you a deductor next year."
    return {"must_deduct": must, "cliff_warning": warn}, msg


@rule("tds.contractor")
def tds_contractor(card: RuleCard, i: dict) -> tuple[dict, str]:
    p = card.params
    if i.get("transporter_exempt"):
        return ({"tds": Decimal("0"), "base": Decimal("0"), "rate": Decimal("0"), "payment_code": None},
                "Transporter owning ten or fewer goods carriages has given a declaration with PAN: no TDS.")
    bill = D(i["bill_base"])
    agg_before, done_before = D(i.get("aggregate_before", 0)), D(i.get("tds_base_already", 0))
    agg_after = agg_before + bill
    single, aggregate = D(p["single_bill_threshold"]), D(p["aggregate_threshold"])
    if agg_after > aggregate:
        base, why = agg_after - done_before, f"year's total {rupees(agg_after)} crosses {rupees(aggregate)}"
    elif bill > single:
        base, why = bill, f"this bill {rupees(bill)} exceeds {rupees(single)}"
    else:
        return ({"tds": Decimal("0"), "base": Decimal("0"), "rate": Decimal("0"), "payment_code": None},
                f"No TDS yet: bill within {rupees(single)} and year's total {rupees(agg_after)} within {rupees(aggregate)}.")
    ind = i["payee_holder_type"] in ("individual", "huf")
    rate = D(p["rate_no_pan"] if not i.get("payee_has_pan", True)
             else p["rate_individual_huf"] if ind else p["rate_others"])
    code = p["payment_code_individual_huf"] if ind else p["payment_code_others"]
    tds = (base * rate / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return ({"tds": tds, "base": base, "rate": rate, "payment_code": code},
            f"Deduct {rupees(tds)} ({rate}% of {rupees(base)}, GST excluded) because the {why}.")


@rule("gst.time_bar")
def time_bar(card: RuleCard, i: dict) -> tuple[dict, str]:
    original, today = as_date(i["due_date"]), as_date(i["check_date"])
    due = as_date(i.get("extended_due") or original)
    if due < original:
        raise ValueError("An extended due date cannot precede the original due date.")
    y = due.year + int(card.params["years"])
    last = date(y, due.month, min(due.day, calendar.monthrange(y, due.month)[1]))
    left = (last - today).days
    msg = (f"Estimated limit {last:%d-%m-%Y} using the due date {due:%d-%m-%Y}. "
           "Verify filing history, due-date notifications, exceptions and portal availability.")
    return {"last_day": last, "days_left": left, "past_estimate": left < 0}, msg


@rule("gst.gstr3b_lock")
def gstr3b_lock(card: RuleCard, i: dict) -> tuple[dict, str]:
    period, table = str(i["period"]), str(i.get("table", "")).strip()
    if not re.fullmatch(r"(0[1-9]|1[012])[0-9]{4}", period):
        raise ValueError("Enter the tax period as MMYYYY.")
    if table == "3.1(d)" or table.startswith("4"):
        return {"applies": False, "locked": None}, "The outward-supply restriction does not cover inward RCM or ITC."
    start = card.params["table_32_from"]
    if table == "3.2" and (period[2:], period[:2]) >= (start[2:], start[:2]):
        return {"applies": True, "locked": True}, (
            "Auto-filled Table 3.2 values are locked. If available, correct the same period in GSTR-1A after "
            "filing GSTR-1 and before filing GSTR-3B. Otherwise check subsequent amendment options.")
    return {"applies": None, "locked": None}, "Verify editability of the specific field and period on the GST portal."


@rule("gst.rcm_rent")
def rcm_rent(card: RuleCard, i: dict) -> tuple[dict, str]:
    p, rent = card.params, D(i["rent"])
    if not rent.is_finite() or rent <= 0 or rent > D("100000000") or rent != rent.quantize(D("0.01")):
        raise ValueError("Enter a positive rent up to ₹10 crore with at most two decimal places.")
    scheme = i.get("shop_scheme")
    out = dict(applies=None, taxable=str(rent), rate=p["rate"], sac=p["sac"], cgst=None, sgst=None,
               igst=None, tax=None, self_invoice_by=None, itc_eligible=False if scheme == "composition" else None)
    if i.get("landlord_registered") is True:
        out.update(applies=False, tax="0.00")
        return out, "Entry 5AB does not apply. Check the landlord's invoice and any other RCM entry separately."
    if i.get("landlord_registered") is not False or scheme not in {"regular_monthly", "regular_qrmp", "composition"}:
        return out, "Confirm the landlord's registration and the recipient's scheme."
    if not i.get("received_on"):
        return out, "Confirm when the rent service was received. Payment alone cannot set the invoice deadline."
    received = as_date(i["received_on"])
    if not card.covers(received):
        raise ValueError("Select the rule version using the receipt date.")
    if scheme == "composition" and not p["composition_excluded"]:
        return out, "Regularised interval. Review amounts already paid. Do not infer a fresh demand, refund or ITC."
    if received < p["invoice_rule_from"]:
        return out, "Receipt predates Rule 47A. Check the historical invoice and liability rules."
    # Payment under s.13(3)(a) is the earlier of the book entry and bank debit.
    events = [as_date(i[k]) for k in ("paid_on", "invoice_issued_on") if i.get(k)]
    if any(not card.covers(day) or day < p["invoice_rule_from"] for day in events):
        return out, "Dates cross a rule change. Verify the tax point and applicable scheme before calculating."
    if scheme == "composition":
        out.update(applies=False, tax="0.00")
        return out, "Composition recipients are excluded from this entry. No input credit."
    if i.get("ordinary_rent") is not True:
        return out, "Confirm ordinary domestic commercial rent. Refer government, special and uncertain cases for review."
    supplier, prop = i.get("supplier_state"), i.get("property_state")
    if not all(code in p["supported_states"] for code in (supplier, prop)):
        return out, "Confirm the supplier location and property state. Special jurisdictions need a separate review."
    same = supplier == prop
    full = rent * D(p["rate"]) / 100
    half = (full / 2).quantize(D("0.01"), rounding=ROUND_HALF_UP) if same else D("0")
    igst = D("0") if same else full.quantize(D("0.01"), rounding=ROUND_HALF_UP)
    tax = half * 2 + igst
    by = received + timedelta(days=p["self_invoice_days"])
    out.update(applies=True, cgst=f"{half:.2f}", sgst=f"{half:.2f}", igst=f"{igst:.2f}",
               tax=f"{tax:.2f}", self_invoice_by=by)
    msg = (f"Estimated reverse charge {rupees(tax)} in cash. Self-invoice deadline {by:%d-%m-%Y} from receipt. "
           "Verify payment, documents and ITC eligibility separately.")
    if len(events) == 2:
        out["tax_point"] = min(events)
        msg += f" Earlier payment or self-invoice date {min(events):%d-%m-%Y}."
    else:
        msg += " Confirm the tax point separately under section 13(3)."
    return out, msg


@rule("itc.blocked_17_5")
def itc_blocked_17_5(card: RuleCard, i: dict) -> tuple[dict, str]:
    codes = card.params["codes"]
    hits, clauses = [], []
    for raw in re.split(r"[\s,;/]+", str(i["hsn"])):
        code = re.sub(r"\D", "", raw)
        prefix = max((k for k in codes if code.startswith(k)), key=len, default=None)
        if prefix:
            c = codes[prefix]
            hits.append({"code": code, **c})
            if c["clause"] not in clauses:
                clauses.append(c["clause"])
    msg = " ".join(f"Check {h['what']} (code {h['code']}) under section 17(5){h['clause']}. {h['check']}"
                   for h in hits) or "No match in the limited code list."
    return ({"maybe_blocked": bool(hits), "clauses": clauses, "hits": hits, "eligible": None},
            msg + " Eligibility unverified. Check actual use, gifts, samples, losses and write-offs. No credit removed.")


def _days(value: Any) -> int:
    if not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError("Use a non-negative whole number of days.")
    return int(value)


@rule("msme.payment_due")
def msme_payment_due(card: RuleCard, i: dict) -> tuple[dict, str]:
    p, kind = card.params, i.get("supplier_kind")
    result = dict(applies=None, pay_by=None, days_left=None, late=None)
    if kind == "medium" or i.get("supplier_is_trader") is True:
        result["applies"] = False
        return result, ("Medium enterprises are outside this rule." if kind == "medium" else
                        "Pure trading is excluded here. Check mixed activities separately.")
    if kind not in p["covered"] or i.get("supplier_is_trader") is not False:
        return result, "Confirm the supplier's qualifying status and whether this supply is pure trading."
    result["applies"] = True
    default = p["no_agreement_days"]
    if i.get("accepted_on") and any(i.get(k) for k in ("delivered_on", "objected_on", "resolved_on")):
        raise ValueError("Use either confirmed acceptance or the delivery and objection history.")
    if (i.get("objected_on") or i.get("resolved_on")) and not (i.get("delivered_on") and i.get("objected_on")):
        return result, "Verify delivery and the written objection date."
    if i.get("delivered_on"):
        accepted = as_date(i["delivered_on"])
        if i.get("objected_on"):
            objection = as_date(i["objected_on"])
            if objection < accepted:
                raise ValueError("An objection cannot precede delivery.")
            if (objection - accepted).days <= default:
                if not i.get("resolved_on"):
                    return result, "Written objection outstanding. Confirm when the supplier resolved it."
                accepted = as_date(i["resolved_on"])
                if accepted < objection:
                    raise ValueError("Resolution cannot precede the objection.")
    elif i.get("accepted_on"):
        accepted = as_date(i["accepted_on"])
    else:
        return result, "Confirm delivery or acceptance. Invoice date alone cannot establish lateness."
    if accepted > as_date(i["check_date"]):
        return result, "Acceptance is in the future. Verify the date before relying on a deadline."
    agreed, written_date = i.get("agreed_days"), i.get("agreed_due")
    no_terms = i.get("no_written_terms") is True
    if sum((agreed is not None, bool(written_date), no_terms)) > 1:
        raise ValueError("Choose one basis for payment terms.")
    if no_terms:
        days, why = default, "no written agreement"
    elif agreed is not None or written_date:
        days = _days((as_date(written_date) - accepted).days if written_date else agreed)
        cap = p["max_agreed_days"]
        days, why = min(days, cap), "statutory maximum" if days > cap else "as agreed"
    else:
        return result, "Confirm written terms or explicitly confirm there is no written agreement."
    by, today = accepted + timedelta(days=days), as_date(i["check_date"])
    paid = as_date(i["paid_on"]) if i.get("paid_on") else None
    if paid and paid > today:
        raise ValueError("Payment cannot be later than the check date.")
    late = (paid or today) > by
    text = f"Payment due {by:%d-%m-%Y}, {days} days from acceptance on {accepted:%d-%m-%Y} ({why})."
    if late:
        text += (" Paid late." if paid else " Overdue if still unpaid.")
        text += " Check the deduction against actual payment and tax year. A year-end balance alone is insufficient."
    result.update(pay_by=by, days_left=(by - today).days if not paid else None, late=late)
    return result, text


def notice_form(value: str) -> str:
    name = re.sub(r"\s+", "", value.upper())
    name = re.sub(r"^(?:FORM)?GST", "", name)
    return re.sub(r"^(DRC|ASMT|REG)-?(?=\d)", r"\1-", name)


@rule("notice.reply_time")
def notice_reply_time(card: RuleCard, i: dict) -> tuple[dict, str]:
    form = notice_form(str(i["form"]))
    issued, today = as_date(i["issued_on"]), as_date(i["check_date"])
    spec = card.params["forms"].get(form)
    stated = as_date(i["stated_reply_by"]) if i.get("stated_reply_by") else None
    served = as_date(i["served_on"]) if i.get("served_on") else None
    extension = as_date(i["extension_by"]) if i.get("extension_by") else None
    out = dict(known_form=bool(spec), reply_by=None, days_left=None, review=True, stated_by=stated,
               served_on=served, extension_by=extension,
               computed_by=None, reply_in=None, what=None, gather=[])
    if not spec:
        return out, "Unknown form. Check the original notice and portal immediately."
    out.update(reply_in=spec["reply_in"], what=spec["what"], gather=spec["gather"])
    if any(d and d < issued for d in (stated, served, extension)) or (served and stated and stated < served):
        return out, "Dates conflict. Check issue, service and printed reply dates immediately."
    if (i.get("allowed_days") is not None and form != "ASMT-10") or (i.get("calendar_due") and form != "REG-17"):
        return out, "Clear dates or allowed days that belong to a different notice form."
    if extension and form != "ASMT-10":
        return out, "Check the authority and terms of the extension against the original notice."
    by = stated
    if form == "ASMT-10":
        if not served:
            return out, "Check the service date and the officer's actual response period immediately."
        if i.get("allowed_days") is not None:
            days = _days(i["allowed_days"])
            if not 1 <= days <= spec["days"]:
                return out, "Check the officer's response period and any authorised extension."
            out["computed_by"] = served + timedelta(days=days)
            if stated and stated != out["computed_by"]:
                return out, "Printed date and service-based calculation differ. Verify immediately."
            by = out["computed_by"]
        if by and (by - served).days > spec["days"] and not extension:
            return out, "Check the authority for further time beyond the ordinary period."
        if extension:
            if extension <= (by or served):
                return out, "Check the extension date against service and the original deadline."
            by = extension
    elif spec["working_days"]:
        # The office calendar must be externally verified. A weekday guess is not a deadline.
        if not served or not i.get("calendar_due"):
            return out, f"Verify {spec['days']} working days from service against the office calendar immediately."
        by = out["computed_by"] = as_date(i["calendar_due"])
        if (by - served).days < spec["days"] or (stated and stated != by):
            return out, "Working-day calculation conflicts with the notice. Verify immediately."
    elif spec["days"]:
        by = out["computed_by"] = issued + timedelta(days=spec["days"])
        if stated and stated != by:
            return out, f"Dates differ. Check the portal immediately, before the earlier date {min(stated, by):%d-%m-%Y}."
    if not by or i.get("unclear_date"):
        return out, "Verify the original communication and portal immediately. No reliable reply deadline."
    left = (by - today).days
    out.update(reply_by=by, days_left=left, review=False)
    return out, f"Reply in {spec['reply_in']} by {by:%d-%m-%Y}. Confirm against the original notice and portal."


@rule("gst.late_fee")
def late_fee(card: RuleCard, i: dict) -> tuple[dict, str]:
    p = card.params
    days = max(0, int(i["days_late"]))
    nil = i["nil_return"] in (True, "true")
    turnover, cash = D(i["turnover"]), D(i["cash_tax"])
    cap = D(p["cap_nil"]) if nil else next(D(c) for upto, c in p["caps_by_turnover"]
                                          if upto is None or turnover <= D(upto))
    fee = min(D(p["per_day_nil" if nil else "per_day"]) * days, cap)
    interest = (cash * D(p["interest_pct_per_year"]) / 100 * days / 365).quantize(D("0.01"))
    return ({"late_fee": str(fee), "interest": str(interest)},
            f"{days} days late: late fee {rupees(fee)} (capped at {rupees(cap)}), interest {rupees(interest)}.")


@rule("ewb.vehicle_no")
def ewb_vehicle_no(card: RuleCard, i: dict) -> tuple[dict, str]:
    no = re.sub(r"[\s-]+", "", str(i["vehicle_no"])).upper()
    if any(re.fullmatch(f, no) for f in card.params["formats"]):
        return {"valid": True, "vehicle_no": no}, f"{no} is a vehicle number in a format the portal accepts."
    return {"valid": False, "vehicle_no": no}, (f"{no} is not a usual vehicle number (state, RTO, series, four digits, "
                                                "e.g. KA09AB1234). A wrong number gets the goods held: check the RC.")


@rule("ewb.pin")
def ewb_pin(card: RuleCard, i: dict) -> tuple[dict, str]:
    pin = str(i["pin"]).strip()
    if re.fullmatch(card.params["pattern"], pin):
        return {"valid": True}, f"PIN {pin} has six digits."
    return {"valid": False}, f"'{pin}' is not a PIN code: six digits, not starting with 0."


@rule("ewb.distance")
def ewb_distance(card: RuleCard, i: dict) -> tuple[dict, str]:
    km = D(i["distance_km"])
    same = str(i["from_pin"]).strip() == str(i["to_pin"]).strip()
    cap = D(card.params["same_pin_max_km" if same else "max_km"])
    if km <= 0 or km > cap:
        why = "both PIN codes are the same" if same else "that is the portal's maximum"
        return {"ok": False, "max_km": int(cap)}, f"{km} km is not allowed: at least 1 and at most {cap} km ({why})."
    return {"ok": True, "max_km": int(cap)}, (f"{km} km is within {cap} km. The portal also refuses more than "
                                              f"{card.params['over_portal_pct']}% over its own PIN-to-PIN distance.")
