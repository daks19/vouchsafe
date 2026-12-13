"""Per supplier: credit at risk, what is wrong, and every message sent about it (the evidence of chasing)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Callable

from gstagent import gstin

AGES = (("0-30", 30), ("31-60", 60), ("61+", None))  # days since the invoice date, upper bound included


def age(r: dict, today: date) -> tuple[int, str]:
    """A reconcile row's age in days since its invoice date, and its bucket."""
    days = (today - date.fromisoformat((r["books"] or r["gstr2b"])["date"])).days
    return days, next(k for k, top in AGES if top is None or days <= top)


def vendors(rows: list[dict], names: dict[str, str], cases: dict, views: dict, today: date) -> list[dict]:
    """`rows`: reconcile_api rows; `cases`: id -> case; `views`: id -> view; `names`: case id -> supplier.
    `by_age`: the credit at risk by the invoice's age, each bucket with its invoices (they add up to `at_risk`)."""
    out: dict[str, dict] = {}
    for r in rows:
        v = out.setdefault(r["supplier"], {"supplier": r["supplier"], "bills": 0, "problems": 0,
                                           "at_risk": Decimal("0"), "not_filed": 0, "history": [],
                                           "by_age": {k: {"gst": Decimal("0"), "bills": []} for k, _ in AGES}})
        if Decimal(r["at_risk"]):
            b = v["by_age"][age(r, today)[1]]
            b["gst"] += Decimal(r["at_risk"])
            b["bills"].append((r["books"] or r["gstr2b"])["invoice_no"])
        v["bills"] += 1
        v["problems"] += r["status"] in ("amount_mismatch", "missing_in_2b", "missing_in_books")
        v["not_filed"] += r["status"] == "missing_in_2b"
        v["at_risk"] += Decimal(r["at_risk"])
    for cid in cases:
        if (v := out.get(names.get(cid, ""))) and cases[cid]["workflow"] == "W2":
            v["history"] += [{**e, "case_id": cid} for e in views[cid]["timeline"]
                             if e["kind"] in ("supplier.messaged", "supplier.replied", "portal.checked")]
    for v in out.values():
        v["history"].sort(key=lambda e: e["at"])
        v["status"] = "not filed" if v["not_filed"] else "differs" if v["problems"] else "filed"
        v["at_risk"] = str(v["at_risk"])
        v["by_age"] = {k: {**b, "gst": str(b["gst"])} for k, b in v["by_age"].items()}
    return sorted(out.values(), key=lambda v: (-Decimal(v["at_risk"]), v["supplier"]))


def page(name: str, rows: list[dict], names: dict[str, str], cases: dict[str, dict], messages: list[dict],
         today: date) -> dict | None:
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
                 "held": r["at_risk"], "age_days": age(r, today)[0], "age": age(r, today)[1]} for r in bills if r["status"] in ("amount_mismatch", "missing_in_2b", "missing_in_books")]
    hold = sum((Decimal(p["held"]) for p in problems if p["status"] in ("missing_in_2b", "amount_mismatch")), Decimal("0"))
    return {"supplier": name, "problems": problems, "hold": str(hold), "latest": ours[0] if ours else None,
            "bills": [{"status": r["status"], "reason": r["reason"], "case_id": r["case_id"],
                       **(r["books"] or r["gstr2b"]), "in_books": r["books"] is not None,
                       "in_gstr2b": r["gstr2b"] is not None} for r in bills],
            "in_books": len(in_books), "in_books_and_2b": sum(r["gstr2b"] is not None for r in in_books),
            "open_cases": open_, "closed_cases": len(mine) - len(open_),
            "open_stake": str(sum((Decimal(c["stake"]) for c in open_ if c["stake"]), Decimal("0"))),
            "messages": ours}


def filing(records: list, status: dict | None) -> dict:
    """When a supplier filed the sales return this GSTR-2B rests on (facts only, no on-time verdict) and their
    registration status from the simulated portal. `records`: that supplier's PortalRecords."""
    seen = {(r.supprd, r.supfildt) for r in records if r.supfildt and r.supprd}
    filed = [{"period": f"{p[:2]}-{p[2:]}", "on": d.isoformat()} for p, d in sorted(seen, key=lambda x: x[1])]
    return {"filed": filed, "registration": (status or {}).get("status"), "since": (status or {}).get("effective_from"),
            "simulated": True}


def check_all(named: dict[str, str], records: list, status_of: Callable[[str], dict]) -> list[dict]:
    """Every supplier GSTIN checked in one go: its check digit, its registration status (simulated portal) and the last
    date GSTR-2B shows it filed GSTR-1. `named`: GSTIN as captured -> supplier name. A GSTIN that fails its check digit
    is never looked up. Facts only: a late filing is not a verdict."""
    filed: dict[str, date] = {}
    for r in records:
        if r.supfildt and r.supfildt > filed.get(r.ctin, date.min):
            filed[r.ctin] = r.supfildt
    seen: dict[str, dict] = {}  # one row per GSTIN: a misread copy in the books joins its repaired form
    for raw, name in named.items():
        g = gstin.check(raw)
        key = g.gstin if g.valid else raw
        if key in seen:
            if raw != key:
                seen[key]["read_as"] = raw
            continue
        st = status_of(g.gstin) if g.valid else None
        seen[key] = {"supplier": name, "gstin": key, "read_as": raw if raw != key else None, "valid": g.valid,
                     "registration": st["status"] if st else None, "since": st["effective_from"] if st else None,
                     "filed_gstr1_on": filed[g.gstin].isoformat() if g.valid and g.gstin in filed else None}
    return sorted(seen.values(), key=lambda r: (r["valid"], r["registration"] != "Cancelled", r["supplier"]))


def totals(vs: list[dict]) -> dict:
    """The Vendor chase headline: credit at risk across suppliers, by the invoice's age, and how many have a problem."""
    return {"at_risk": str(sum((Decimal(v["at_risk"]) for v in vs), Decimal("0"))),
            "by_age": {k: str(sum((Decimal(v["by_age"][k]["gst"]) for v in vs), Decimal("0"))) for k, _ in AGES},
            "suppliers": len(vs), "with_problems": sum(1 for v in vs if v["problems"])}
