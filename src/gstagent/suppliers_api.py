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
