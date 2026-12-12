"""One client's purchase register beside GSTR-2B, and the IMS board. Figures come from the files and rule cards."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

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
        diff = {f: str((Decimal(left[f]) if left else Decimal("0")) - (Decimal(right[f]) if right else Decimal("0")))
                for f in ("taxable", "tax")}  # books minus 2B, as in the summary
        out.append({"status": status, "supplier": b.supplier_name if b else p.trdnm, "books": left, "gstr2b": right, "diff": diff,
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


# The Return pack's lines: what goes into GSTR-3B, then everything not in that figure and why (gstagent.credit).
ITC_LINES = {
    "ready": ("Ready to claim", "Matches GSTR-2B and no open case holds it back. Your CA checks before claiming."),
    "as_filed": ("Claimable as filed, if your CA agrees", "The supplier reported a different amount. The GST in "
                 "GSTR-2B (the lower amount) can be claimed once your CA agrees (rule itc.amount_mismatch), so it is not "
                 "in the figure above yet. The difference is held back for the supplier's correction."),
    "not_reported": ("Held back: not reported yet", "The supplier has not reported the bill in GSTR-2B. "
                     "It can be claimed once they do."),
    "amount_differs": ("Held back: a different amount", "The difference waits for the supplier's correction."),
    "cancelled": ("Held back: registration cancelled", "The supplier's registration was cancelled from an earlier "
                  "date. Your CA decides, using the evidence pack."),
    "duplicates": ("Duplicate entry", "The same bill is in the books twice. The copy is never claimed."),
    "portal_only": ("On the portal, no bill", "In GSTR-2B, but the shop has no bill, so it is not in the books. "
                    "Not claimed."),
    "later": ("Comes in a later month", "The supplier corrected it; the credit lands in a later month."),
}


def itc_table(b: dict) -> list[dict]:
    """`b`: `credit.breakdown(...)`. One line per kind that has bills; money as Decimal (the API sends text)."""
    def line(kind: str, bucket: dict, held: bool = True) -> dict:
        lst = bucket["list"]
        title, why = ITC_LINES[kind]
        total = lambda k: sum((x[k] for x in lst if x[k] is not None), Decimal("0")) if any(x[k] is not None for x in lst) else None
        return {"kind": kind, "line": title, "why": why, "bills": len(lst), "igst": None, "cgst": None, "sgst": None,
                "book_gst": total("book_gst"), "gstr2b_gst": total("gstr2b_gst"),
                "held": total("held") if held else None, "list": lst,
                "gst": total("held" if held else "book_gst")}  # the one figure the money picture shows for the line
    out = [{**line("ready", b["ready"], held=False), "bills": b["ready"]["bills"],  # invoices; credit notes are lines
            **{h: b["ready"][h] for h in ("igst", "cgst", "sgst")}}]
    if b["as_filed"]["bills"]:
        out.append({**line("as_filed", b["as_filed"], held=False), "gstr2b_gst": b["as_filed"]["gst"], "gst": b["as_filed"]["gst"]})
    out += [line(k["kind"], k) for k in b["held"]["by_kind"]]
    out += [line(k, b[k], held=k != "duplicates") for k in ("duplicates", "portal_only", "later") if b[k]["bills"]]
    return out