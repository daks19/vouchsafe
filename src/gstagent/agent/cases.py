"""Turn reconciliation results and portal events into agent cases: one case per mismatch."""

from __future__ import annotations

from datetime import date

from gstagent import data, gstin
from gstagent.language import STATE_LANGUAGE
from gstagent.matcher import key, norm_inv as key_inv
from gstagent.models import BookEntry, DocType, Match, MatchStatus, PortalRecord
from gstagent.rules import RuleBook

RULES = RuleBook.load()

RECEIVER = data.SCENARIO["receiver"]  # sample shop: "Manju", a fictional persona (spec §2)
CAFE_HELPER = "Kavya (JanAI Café helper, visits the shop)"  # the assisted path: a local helper checks in person


def _dd(d: date) -> str:
    return d.strftime("%d-%m-%Y")


def report_by(invoice_date: date, filing: str | None, state_code: str) -> date:
    """The last day the supplier can report this invoice in time (gst.filing_calendar): the 11th of the next month for
    a monthly filer, else the quarterly GSTR-1 date (we can't tell an unknown supplier isn't quarterly)."""
    if filing == "monthly":
        return RULES.evaluate("gst.filing_calendar", invoice_date, scheme="regular_monthly", state_code=state_code,
                              period=f"{invoice_date:%m%Y}").value["gstr1_or_iff"]
    q_end = date(invoice_date.year, -(-invoice_date.month // 3) * 3, 1)
    return RULES.evaluate("gst.filing_calendar", q_end, scheme="regular_qrmp", state_code=state_code,
                          period=f"{q_end:%m%Y}").value["gstr1_or_iff"]


def not_yet(m: Match, b: BookEntry, period: str, today: date, filing: str | None, state_code: str) -> str | None:
    """Why a bill missing from this GSTR-2B is not chased now, or None to chase it. A supplier is only asked once they
    are late, and only about a bill of this GSTR-2B's month."""
    if m.status != MatchStatus.MISSING_IN_2B:
        return None  # reported with a different amount: the supplier did file, so asking them to fix it is fair
    start = period_start(period)
    end = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    month = f"{start:%m-%Y}"
    if b.invoice_date >= end:
        return f"Dated {_dd(b.invoice_date)}, after {month}: it belongs to a later GSTR-2B."
    if b.invoice_date < start:
        return f"Dated {_dd(b.invoice_date)}, before {month}: check it against that month's GSTR-2B."
    due = report_by(b.invoice_date, filing, state_code)
    if today <= due:
        if filing == "monthly":
            return f"Not late yet: the supplier can still report it by {_dd(due)}."
        return (f"Not late yet if the supplier files quarterly: they can still report it by {_dd(due)}. If they file "
                "monthly, put 'monthly' in the supplier_filing column of the purchase register and upload it again.")
    return None


def from_matches(matches: list[Match], books: list[BookEntry], portal: list[PortalRecord], period: str,
                 shop_lang: str | None = None, shop: data.Shop = data.SAMPLE, today: date | None = None,
                 skipped: list[dict] | None = None) -> list[dict]:
    """W1 for a portal line with no bill; W2 for a bill the supplier has not reported or reported wrongly, once the
    supplier is late. A bill not chased yet goes into `skipped` with the reason, when given.

    Each case carries the recipient's language: the shop's for W1, the supplier's own for W2.
    """
    shop_lang = shop_lang or shop.profile.preferred_language
    today = today or shop.today
    by_id = {b.id: b for b in books}
    by_key = {key(p): p for p in portal}
    suppliers = shop.suppliers()
    state = shop.profile.state_code
    reported = {p.ctin for p in portal}  # suppliers who reported something in this GSTR-2B: they filed this cycle
    cases = []
    for m in matches:
        if m.status == MatchStatus.MISSING_IN_BOOKS:
            p = by_key[m.portal_key]
            if p.doc_type == DocType.CREDIT_NOTE:
                continue  # a credit note is a W4 case (credit_notes), never "did it arrive?"
            cases.append({"case_id": f"W1:{m.portal_key}", "workflow": "W1", "facts": {
                "period": period, "ctin": p.ctin, "supplier": p.trdnm, "invoice_no": p.inum,
                "invoice_date": p.dt.isoformat(), "value": str(p.val), "tax": str(p.igst + p.cgst + p.sgst), "to": shop.receiver, "lang": shop_lang}})
        elif m.status in (MatchStatus.MISSING_IN_2B, MatchStatus.AMOUNT_MISMATCH):
            b = by_id[m.book_id]
            g = gstin.check(b.supplier_gstin_raw)
            if not g.valid:
                continue  # can't message a supplier we can't identify; the CA queue already shows it
            sup = suppliers.get(g.gstin, {})
            name = sup.get("name") or b.supplier_name  # a photo gives the name as printed, often in capitals
            # how often they file: the register or supplier list says so; a supplier who reported other bills in
            # this GSTR-2B has filed for the month, so one left out is late like a monthly filer's
            filing = sup.get("filing") or ("monthly" if g.gstin in reported else None)
            why = not_yet(m, b, period, today, filing, state)
            if why:
                if skipped is not None:
                    skipped.append({"bill_id": b.id, "supplier": name, "invoice_no": b.invoice_no,
                                    "invoice_date": b.invoice_date.isoformat(), "why": why})
                continue
            facts = {"period": period, "ctin": g.gstin, "supplier": name, "invoice_no": b.invoice_no,
                     "invoice_date": b.invoice_date.isoformat(), "taxable": str(b.taxable_value), "tax": str(b.tax),
                     "at_risk": str(m.itc_at_risk),
                     "problem": m.status.value, "to": f"{name} ({sup.get('phone', 'no phone on file')})",
                     "lang": sup.get("language") or STATE_LANGUAGE.get(g.gstin[:2], "en-IN")}
            if m.status == MatchStatus.AMOUNT_MISMATCH:
                facts["filed_taxable"] = str(by_key[m.portal_key].txval)
                facts["filed_date"] = by_key[m.portal_key].dt.isoformat()
                facts["filed_tax"] = str(by_key[m.portal_key].tax)  # as filed in GSTR-2B, never rate x taxable
                facts["filed_invoice_no"] = by_key[m.portal_key].inum
                facts["filed_value"] = str(by_key[m.portal_key].val)  # the invoice value IMS shows for this record
            cases.append({"case_id": f"W2:{b.id}", "workflow": "W2", "facts": facts,
                          "bill": b.model_dump(mode="json")})
    chased: dict[str, list[dict]] = {}
    for c in cases:
        if c["workflow"] == "W2":
            chased.setdefault(c["facts"]["ctin"], []).append(c)
    for same in chased.values():
        if len(same) > 1:  # one supplier, one message listing every bill (graph.w2_ask)
            same.sort(key=lambda c: (c["facts"]["invoice_date"], c["facts"]["invoice_no"]))
            group = [{"case_id": c["case_id"], **c["facts"]} for c in same]
            for c in cases:
                if c in same:
                    c["group"] = group
    return cases


def credit_notes(records: list[PortalRecord], books: list[BookEntry], period: str, shop: data.Shop = data.SAMPLE,
                 shop_lang: str | None = None) -> list[dict]:
    """W4: one case per credit note in this GSTR-2B (IMS). Each fact is yes, no or unknown, never inferred from another:
    being in the purchase register says the note exists, not why it was issued or whether credit was taken on it."""
    registered = {(gstin.check(b.supplier_gstin_raw).gstin, key_inv(b.invoice_no)) for b in books
                  if b.doc_type == DocType.CREDIT_NOTE}
    out = []
    for p in records:
        if p.doc_type != DocType.CREDIT_NOTE or p.rev == "Y":
            continue  # reverse charge is outside IMS (ims.treatment)
        out.append({"case_id": f"W4:{key(p)}", "workflow": "W4", "facts": {
            "period": period, "ctin": p.ctin, "supplier": p.trdnm, "invoice_no": p.inum, "invoice_date": p.dt.isoformat(),
            "taxable": str(p.txval), "tax": str(p.tax), "igst": str(p.igst), "cgst": str(p.cgst), "sgst": str(p.sgst),
            "in_register": "yes" if (p.ctin, key_inv(p.inum)) in registered else "no",
            "credit_taken_on_original": "unknown", "already_reversed": "unknown",
            "to": f"Owner ({shop.profile.trade_name or shop.profile.legal_name})",  # discounts are the owner's deal
            "lang": shop_lang or shop.profile.preferred_language, "filing": shop.profile.scheme.value}})
    return out


def cancellation(ctin: str, period: str) -> dict:
    """W3: a supplier's registration may have been cancelled from a past date. The agent checks the portal itself."""
    return {"case_id": f"W3:{ctin}", "workflow": "W3", "facts": {"period": period, "ctin": ctin}}


def period_start(period: str) -> date:
    return date(int(period[2:]), int(period[:2]), 1)
