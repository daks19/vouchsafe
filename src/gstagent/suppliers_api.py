"""Per supplier: credit at risk, what is wrong, and every message sent about it (the evidence of chasing)."""

from __future__ import annotations

from decimal import Decimal


def vendors(rows: list[dict], names: dict[str, str], cases: dict, views: dict) -> list[dict]:
    """`rows`: reconcile_api rows; `cases`: id -> case; `views`: id -> view; `names`: case id -> supplier."""
    out: dict[str, dict] = {}
    for r in rows:
        v = out.setdefault(r["supplier"], {"supplier": r["supplier"], "bills": 0, "problems": 0,
                                           "at_risk": Decimal("0"), "not_filed": 0, "history": []})
        v["bills"] += 1
        v["problems"] += r["status"] in ("amount_mismatch", "missing_in_2b", "missing_in_books")
        v["not_filed"] += r["status"] == "missing_in_2b"
        v["at_risk"] += Decimal(r["at_risk"])
    for cid in cases:
        if (v := out.get(names.get(cid, ""))) and cases[cid]["workflow"] == "W2":
            v["history"] += [{**e, "case_id": cid} for e in views[cid]["timeline"]
                             if e["kind"] in ("supplier.messaged", "portal.checked")]
    for v in out.values():
        v["history"].sort(key=lambda e: e["at"])
        v["status"] = "not filed" if v["not_filed"] else "differs" if v["problems"] else "filed"
        v["at_risk"] = str(v["at_risk"])
    return sorted(out.values(), key=lambda v: (-Decimal(v["at_risk"]), v["supplier"]))


def page(name: str, rows: list[dict], names: dict[str, str], cases: dict[str, dict], messages: list[dict]) -> dict | None:
    """One supplier: their bills, how many of them GSTR-2B shows, their cases with the GST at stake, and every
    message and reply on those cases. `cases`: case id -> {"workflow", "status", "stake"} (stake: (label, amount) or
    None); `messages`: conversations_api.messages. None when nothing names this supplier."""
    bills = [r for r in rows if r["supplier"] == name]
    mine = {cid: c for cid, c in cases.items() if names.get(cid) == name}
    if not bills and not mine:
        return None
    in_books = [r for r in bills if r["books"]]
    open_ = [{"case_id": cid, "workflow": c["workflow"], "status": c["status"],
              "stake_label": c["stake"][0] if c["stake"] else None, "stake": str(c["stake"][1]) if c["stake"] else None}
             for cid, c in mine.items() if c["status"] not in ("resolved", "declined")]
    ours = [m for m in messages if m["case_id"] in mine]  # newest first
    problems = [{"invoice_no": (r["books"] or r["gstr2b"])["invoice_no"], "status": r["status"], "case_id": r["case_id"],
                 "book_gst": r["books"]["tax"] if r["books"] else None, "gstr2b_gst": r["gstr2b"]["tax"] if r["gstr2b"] else None,
                 "held": r["at_risk"]} for r in bills if r["status"] in ("amount_mismatch", "missing_in_2b", "missing_in_books")]
    return {"supplier": name, "problems": problems, "latest": ours[0] if ours else None,
            "bills": [{"status": r["status"], "reason": r["reason"], "case_id": r["case_id"],
                       **(r["books"] or r["gstr2b"]), "in_books": r["books"] is not None,
                       "in_gstr2b": r["gstr2b"] is not None} for r in bills],
            "in_books": len(in_books), "in_books_and_2b": sum(r["gstr2b"] is not None for r in in_books),
            "open_cases": open_, "closed_cases": len(mine) - len(open_),
            "open_stake": str(sum((Decimal(c["stake"]) for c in open_ if c["stake"]), Decimal("0"))),
            "messages": ours}
