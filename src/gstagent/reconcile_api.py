"""One client's purchase register beside GSTR-2B, and the IMS board. Figures come from the files and rule cards."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from gstagent import readback
from gstagent.agent.graph import RULES
from gstagent.matcher import AMOUNT_TOLERANCE, key, norm_inv
from gstagent.models import BookEntry, Match, MatchStatus, PortalRecord


def _side(invoice: str, day: date, taxable: Decimal, tax: Decimal) -> dict:
    return {"invoice_no": invoice, "date": day.isoformat(), "taxable": str(taxable), "tax": str(tax)}


def rows(books: list[BookEntry], portal: list[PortalRecord], matches: list[Match], cases: dict) -> list[dict]:
    """`cases`: case id -> the case. "partly" = matched, but the number or date is written differently."""
    by_id, by_key = {b.id: b for b in books}, {key(p): p for p in portal}
    out = []
    for m in matches:
        b, p = by_id.get(m.book_id), by_key.get(m.portal_key)
        left = b and _side(b.invoice_no, b.invoice_date, b.taxable_value, b.tax)
        right = p and _side(p.inum, p.dt, p.txval, p.igst + p.cgst + p.sgst)
        differs = []
        if left and right:
            differs = [k for k in ("date", "invoice_no") if (norm_inv(left[k]) if k == "invoice_no" else left[k])
                       != (norm_inv(right[k]) if k == "invoice_no" else right[k])]
            differs += [k for k in ("taxable", "tax")
                        if abs(Decimal(left[k]) - Decimal(right[k])) > AMOUNT_TOLERANCE]
        status = m.status.value
        if m.status == MatchStatus.MATCHED and (differs or left["invoice_no"] != right["invoice_no"]):
            status = "partly"
        case = next((c for c in (f"W2:{m.book_id}", f"W1:{m.portal_key}") if c in cases), None)
        out.append({"status": status, "supplier": b.supplier_name if b else p.trdnm, "books": left, "gstr2b": right,
                    "differs": differs, "reason": m.reason, "at_risk": str(m.itc_at_risk), "case_id": case})
    return out


ORDER = ("matched", "partly", "amount_mismatch", "missing_in_2b", "missing_in_books", "duplicate_in_books")


def summary(rows: list[dict]) -> list[dict]:
    """One line per status, and a total: bills, taxable value and GST in the books, in GSTR-2B, and the difference
    (books minus 2B). Amounts are exact Decimals sent as text."""
    def side(rs, k):
        got = [r[k] for r in rs if r[k]]
        return {"count": len(got), "taxable": sum((Decimal(x["taxable"]) for x in got), Decimal("0")),
                "tax": sum((Decimal(x["tax"]) for x in got), Decimal("0"))}

    def line(status, rs):
        b, g = side(rs, "books"), side(rs, "gstr2b")
        diff = {f: b[f] - g[f] for f in b}
        return {"status": status, **{n: {f: v if f == "count" else str(v) for f, v in d.items()} for n, d in (("books", b), ("gstr2b", g), ("diff", diff))}}

    return [line(st, rs) for st in ORDER if (rs := [r for r in rows if r["status"] == st])] + [line("total", rows)]


IMS_ACTIONS = ("NO_ACTION", "ACCEPTED", "REJECTED", "PENDING")


def ims_rows(records: list[dict], portal: list[PortalRecord], queue: dict) -> list[dict]:
    """The portal's IMS records, each with the CA's decision waiting to be pushed (`queue`: key -> decision)."""
    by_key = {key(p): p for p in portal}
    out = []
    for r in records:
        p, q = by_key[r["key"]], queue.get(r["key"])
        tax = p.igst + p.cgst + p.sgst
        out.append({**r, "tax": str(tax), "date": p.dt.isoformat(),
                    "reversal": str(tax) if r["doc_type"] == "CRN" else None,  # ITC to reduce if accepted
                    "chosen": q["action"] if q else None, "reason": q["reason"] if q else None,
                    "queue": q["state"] if q else None, "error": q.get("error") if q else None})
    return out


def check_decision(p: PortalRecord, action: str, reason: str, on: date) -> str | None:
    """Why this decision can't be taken, or None."""
    if action not in IMS_ACTIONS:
        return "Unknown action."
    if action in ("REJECTED", "PENDING") and not reason.strip():
        return "Give a reason for Reject or Pending."
    r = RULES.evaluate("ims.treatment", on, doc_type=p.doc_type.value, action=action, reverse_charge=p.rev == "Y")
    return None if r.value["allowed"] else r.explanation


def itc_table(books: list[BookEntry], matches: list[Match], views: list[dict]) -> list[dict]:
    """The books' GST by tax head: the bills the read-back counts as matching, and the rest, each with its bills.
    `views`: each case's view, as for the read-back, so the two never disagree."""
    by_id = {b.id: b for b in books}
    ok, held = readback.items(matches, by_id, views)
    ok_ids = {b.id for b in ok}
    rest = [by_id[m.book_id] for m in matches if m.book_id and m.book_id not in ok_ids]
    w3 = {i: it["case"]["case_id"] for it in held if it["kind"] == "cancelled" for i in it["ids"]}
    cases = {v["case_id"] for v in views}

    def bill(b: BookEntry) -> dict:
        case = f"W2:{b.id}" if f"W2:{b.id}" in cases else w3.get(b.id)
        return {"supplier": b.supplier_name, "invoice_no": b.invoice_no, "date": b.invoice_date.isoformat(),
                "tax": str(b.tax), "case_id": case}
    return [{"line": line, "bills": len(bills), **{h: str(sum((getattr(b, h) for b in bills), Decimal("0")))
                                                   for h in ("igst", "cgst", "sgst")},
             "list": [bill(b) for b in bills]}
            for line, bills in (("Bills matched with GSTR-2B (CA checks before claiming)", ok),
                                ("Bills not claimed for now (see Still missing)", rest))]
