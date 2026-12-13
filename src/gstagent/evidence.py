"""What the matcher gets right on this client's files, counted against planted answers (expected_matches.json)."""
from __future__ import annotations

import json

from gstagent import data
from gstagent.agent import cases as agent_cases
from gstagent.matcher import reconcile
from gstagent.models import MatchStatus
from gstagent.rules import RuleBook

RULES = RuleBook.load()
NOTE = ("Each sample bill has a planted answer in expected_matches.json. This counts how many the matcher found "
        "on this client's files.")
NONE = "No planted answers for this client. Matching is measured on the sample data."


def matching(shop: data.Shop) -> dict:
    f = shop.dir / "expected_matches.json"
    if not f.exists():
        return {"checked": 0, "right": 0, "misses": [], "note": NONE}
    want = json.loads(f.read_text())
    got = reconcile(shop.books(), data.portal_records_from_2b(shop.gstr2b()), RULES, agent_cases.period_start(shop.period))
    by_book = {m.book_id: m for m in got if m.book_id}
    flagged = {m.portal_key for m in got if m.status == MatchStatus.MISSING_IN_BOOKS}
    misses, right = [], 0
    for bid, w in want["books"].items():
        m = by_book.get(bid)
        if m and m.status.value == w["status"]:
            right += 1
        else:
            misses.append({"item": bid, "expected": w["status"], "got": m.status.value if m else "not found",
                           "scenario": w["scenario"]})
    for key in want.get("portal_only", []):
        if key in flagged:
            right += 1
        else:
            misses.append({"item": key, "expected": MatchStatus.MISSING_IN_BOOKS.value, "got": "not flagged",
                           "scenario": "portal only"})
    return {"checked": len(want["books"]) + len(want.get("portal_only", [])), "right": right, "misses": misses, "note": NOTE}
