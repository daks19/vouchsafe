"""Every money total, computed once, so the Return pack, Owner view, Impact, Cases and Ask never disagree.

- Ready to claim: bills that match GSTR-2B and no open case holds back (the read-back's first line).
- Claimable as filed: on a bill the supplier reported with a different amount, the GST that GSTR-2B shows
  (`itc.amount_mismatch`). The CA decides whether to claim it now, so it is shown, never added to Ready to claim.
- Held back: book bills a case holds: the supplier has not reported it, the difference on a different amount, or the
  supplier's registration was cancelled.
- On the portal, no bill: an invoice in GSTR-2B the shop has no bill for. It is not in the books, so never held back.
- Duplicate entries: the same bill twice in the books; the copy is never claimed.
- Later: credit that a supplier's correction moves to a later month.
- GST at stake on open cases: held back plus on-the-portal-no-bill, on the cases still open (the Cases page total).

Built on `readback.items`, which decides what the read-back counts; this module only names and adds. Money is Decimal.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from gstagent import readback
from gstagent.models import BookEntry, Match, MatchStatus, PortalRecord
from gstagent.rules.logic import _rulebook

ZERO = Decimal("0")
HELD_KINDS = ("not_reported", "amount_differs", "cancelled")  # the order every page lists them in


def _line(supplier: str, invoice_no: str, on: date, book: Decimal | None, filed: Decimal | None, held: Decimal,
          case_id: str | None) -> dict:
    return {"supplier": supplier, "invoice_no": invoice_no, "date": on.isoformat(), "book_gst": book,
            "gstr2b_gst": filed, "held": held, "case_id": case_id}


def _bucket(lines: list[dict], key: str = "held") -> dict:
    return {"bills": len(lines), "gst": sum((x[key] or ZERO for x in lines), ZERO), "list": lines}


def breakdown(matches: list[Match], bills: dict[str, BookEntry], portal: dict[str, PortalRecord], cases: list[dict],
              period_start: date, open_ids: set[str] | None = None, ims: dict[str, dict] | None = None) -> dict:
    """`portal`: GSTR-2B records by `"ctin|inum"` (`Match.portal_key`). `cases`: case views as for the read-back.
    `open_ids`: the cases still open (None: all of them), for the at-stake total."""
    ok, items = readback.items(matches, bills, cases)
    match_of = {m.book_id: m for m in matches if m.book_id}

    def filed(book_id: str) -> PortalRecord | None:
        m = match_of.get(book_id)
        return portal.get(m.portal_key) if m and m.portal_key else None

    def book_line(b: BookEntry, held: Decimal, case_id: str | None) -> dict:
        p = filed(b.id)
        return _line(b.supplier_name, b.invoice_no, b.invoice_date, b.tax, p.tax if p else None, held, case_id)

    ready = [book_line(b, ZERO, None) for b in ok]
    held = {k: [] for k in HELD_KINDS}
    as_filed, portal_only, later = [], [], []
    for it in items:
        c, f = it["case"], it["case"]["facts"]
        cid = c["case_id"]
        if it["kind"] == "no_bill":
            p = portal.get(f"{f['ctin']}|{f['invoice_no']}")
            tax = p.tax if p else Decimal(f.get("tax") or "0")
            line = _line(f.get("supplier") or f["ctin"], f["invoice_no"], p.dt if p else date.fromisoformat(f["invoice_date"]),
                         None, tax, tax, cid)
            portal_only.append({**line, "value": p.val if p else it["amount"]})
        elif it["kind"] == "later":
            b = bills[cid.split(":", 1)[1]]
            later.append(book_line(b, b.tax, cid))
        elif it["kind"] == "cancelled":
            held["cancelled"] += [book_line(bills[i], bills[i].tax, cid) for i in it["ids"]]
        elif it["kind"] == "amount_differs":
            b = bills[cid.split(":", 1)[1]]
            p = filed(b.id)
            r = _rulebook().evaluate("itc.amount_mismatch", period_start, book_tax=b.tax,
                                     gstr2b_tax=p.tax if p else ZERO).value
            held["amount_differs"].append(book_line(b, r["held"], cid))
            as_filed.append({**book_line(b, ZERO, cid), "claimable": r["claim_as_filed"]})
        else:  # not_reported
            b = bills[cid.split(":", 1)[1]]
            held["not_reported"].append(book_line(b, b.tax, cid))
    dup_ids = [m.book_id for m in matches if m.status == MatchStatus.DUPLICATE_IN_BOOKS and m.book_id in bills]
    duplicates = [book_line(bills[i], ZERO, None) for i in dup_ids]

    notes = readback.credit_notes(portal, cases, ims)
    for n in notes:  # a reduction is a negative line in Ready to claim, per tax head
        n["line"] = {**_line(n["supplier"], n["invoice_no"], n["date"], -n["gst"], -n["gst"], ZERO, n["case_id"]),
                     "credit_note": True, "heads": {h: -v for h, v in n["heads"].items()}}
    cut = [n for n in notes if n["state"] == "reduced"]
    ready += [n["line"] for n in cut]

    by_kind = [{"kind": k, **_bucket(held[k]), "book_gst": sum((x["book_gst"] for x in held[k]), ZERO),
                "gstr2b_gst": sum((x["gstr2b_gst"] or ZERO for x in held[k]), ZERO)} for k in HELD_KINDS if held[k]]
    stake: dict[str, Decimal] = {}
    parts = {"held": {"gst": ZERO, "bills": 0}, "portal_only": {"gst": ZERO, "bills": 0}}
    for part, lines in (("held", [x for k in HELD_KINDS for x in held[k]]), ("portal_only", portal_only)):
        for x in lines:
            if open_ids is None or x["case_id"] in open_ids:
                stake[x["case_id"]] = stake.get(x["case_id"], ZERO) + x["held"]
                parts[part] = {"gst": parts[part]["gst"] + x["held"], "bills": parts[part]["bills"] + 1}
    return {
        "ready": {**_bucket(ready, "book_gst"), "bills": len(ok),  # bills counts invoices; a credit note is a line
                  **{h: sum((getattr(b, h) for b in ok), ZERO) - sum((n["heads"][h] for n in cut), ZERO)
                     for h in readback.HEADS}},
        "credit_notes": {"waiting": _bucket([{**n["line"], "held": n["gst"]} for n in notes if n["state"] == "waiting"]),
                         "reduced": _bucket([{**n["line"], "held": n["gst"]} for n in cut])},
        "as_filed": _bucket(as_filed, "claimable"),
        "held": {"bills": sum(k["bills"] for k in by_kind), "gst": sum((k["gst"] for k in by_kind), ZERO), "by_kind": by_kind},
        "portal_only": {**_bucket(portal_only), "value": sum((x["value"] for x in portal_only), ZERO)},
        "duplicates": _bucket(duplicates, "book_gst"),
        "later": _bucket(later),
        "stake_by_case": stake,
        "at_stake": sum(stake.values(), ZERO),
        "at_stake_parts": parts,  # held back / portal invoices with no bill, on the open cases
    }


def jsonable(x):
    """The breakdown for an API answer: every Decimal as exact text (JSON would make it a float)."""
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, dict):
        return {k: jsonable(v) for k, v in x.items()}
    if isinstance(x, list):
        return [jsonable(v) for v in x]
    return x
