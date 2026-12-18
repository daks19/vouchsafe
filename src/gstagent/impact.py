"""The Impact page: what Vouchsafe did for one client's month, counted from the cases, with each figure's method,
sample size and source (the fictional demo or a real client). Nothing here is estimated; the page's estimate is
worked out on screen from the CA's own inputs and is labelled as such."""

from __future__ import annotations

from collections import Counter
from gstagent import language
from gstagent.rules.logic import rupees

def _n(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


KIND = {"W1": "on the portal, no bill", "W2": "GSTR-2B differs from the bill", "W3": "supplier's GSTIN cancelled",
        "W4": "supplier's credit note"}


def build(period: str, real: bool, books, money: dict, views: list[dict], statuses: dict[str, str], notes: dict) -> dict:
    """`money`: `credit.breakdown(...)`, so these totals are the Return pack's and the Cases page's. `views` are case
    views with case_id, workflow, facts, outbox and timeline; `statuses` the dashboard's status per case; `notes` the
    CA's and suppliers' notes per case."""
    ready, held, portal = money["ready"], money["at_stake_parts"]["held"], money["at_stake_parts"]["portal_only"]
    kinds = Counter(v["workflow"] for v in views)
    settled = sum(statuses.get(v["case_id"]) == "resolved" for v in views)
    sent = [m for v in views for m in v.get("outbox", []) if not m.get("grouped")]  # a shared message counts once
    langs = sorted({language.LANGUAGES.get(m["lang"], m["lang"]) for m in sent})
    replies = sum(e["kind"] in ("shop.replied", "owner.replied") for v in views for e in v.get("timeline", [])) \
        + sum(e.get("kind") == "supplier.replied" for ns in notes.values() for e in ns)
    n = len(views)
    rows = [
        {"label": "Bills checked against GSTR-2B", "value": f"{len(books)} bills", "n": len(books),
         "method": "Every bill in the purchase register compared with GSTR-2B by the tested matching rules."},
        {"label": "Ready to claim", "value": f"{rupees(ready['gst'])} on {ready['bills']} bills", "n": ready["bills"],
         "method": "Bills that match GSTR-2B and no open case holds back; the same figure as the owner's read-back "
                   "and the Return pack."},
        {"label": "Follow-ups opened", "value": f"{n} cases", "n": n,
         "method": "One case per mismatch: " + "; ".join(f"{kinds[w]} {KIND[w]}" for w in KIND if kinds[w]) + "." if n
         else "One case per mismatch the rules found."},
        {"label": "GST at stake on open cases", "value": f"{rupees(money['at_stake'])} on {len(money['stake_by_case'])} cases",
         "n": len(money["stake_by_case"]),
         "method": f"Held back by open cases {rupees(held['gst'])} on {_n(held['bills'], 'bill')}, plus {rupees(portal['gst'])} on "
                   f"{_n(portal['bills'], 'portal invoice')} with no bill; the same figure as the Cases page. Bills held by a settled case still show as held back in the Return pack."},
        {"label": "Messages sent after a person approved", "value": f"{len(sent)}" + (f" in {', '.join(langs)}" if langs else ""),
         "n": len(sent), "method": "Counted from each case's sent messages; nothing goes out without an approval."},
        {"label": "Replies read", "value": str(replies), "n": replies,
         "method": "Shop, owner and supplier replies recorded on the cases."},
        {"label": "Cases settled", "value": f"{settled} of {n}", "n": n,
         "method": "A case is settled when its last step is done: the bill matched, the reply settled it, or the CA decided."},
    ]
    source = ("This client's real files for the month" if real
              else "Demo: a sample shop with fictional data; replies are simulated")
    return {"period": period, "real": real, "source": source, "rows": rows, "cases": n}
