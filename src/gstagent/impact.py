"""The Impact page: what Vouchsafe did for one client's month, counted from the cases, with each figure's method,
sample size and source (the fictional demo or a real client). Nothing here is estimated; the page's estimate is
worked out on screen from the CA's own inputs and is labelled as such."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal

from gstagent import language, readback
from gstagent.rules.logic import rupees

KIND = {"W1": "on the portal, no bill", "W2": "GSTR-2B differs from the bill", "W3": "supplier's GSTIN cancelled"}


def build(period: str, real: bool, books, matches, views: list[dict], statuses: dict[str, str], notes: dict) -> dict:
    """`views` are case views with case_id, workflow, facts, outbox and timeline; `statuses` the dashboard's status
    per case; `notes` the CA's and suppliers' notes per case."""
    by_id = {b.id: b for b in books}
    ok, _ = readback.items(matches, by_id, views)
    ok_tax = sum((b.tax for b in ok), Decimal("0"))
    kinds = Counter(v["workflow"] for v in views)
    settled = sum(statuses.get(v["case_id"]) == "resolved" for v in views)
    risk = [Decimal(v["facts"]["at_risk"]) for v in views if v["facts"].get("at_risk")]
    sent = [m for v in views for m in v.get("outbox", [])]
    langs = sorted({language.LANGUAGES.get(m["lang"], m["lang"]) for m in sent})
    replies = sum(e["kind"] == "shop.replied" for v in views for e in v.get("timeline", [])) \
        + sum(e.get("kind") == "supplier.replied" for ns in notes.values() for e in ns)
    n = len(views)
    rows = [
        {"label": "Bills checked against GSTR-2B", "value": f"{len(books)} bills", "n": len(books),
         "method": "Every bill in the purchase register compared with GSTR-2B by the tested matching rules."},
        {"label": "Credit ready to claim", "value": f"{rupees(ok_tax)} on {len(ok)} bills", "n": len(ok),
         "method": "Bills that match GSTR-2B and no open case holds back; the same figure as the owner's read-back."},
        {"label": "Follow-ups opened", "value": f"{n} cases", "n": n,
         "method": "One case per mismatch: " + "; ".join(f"{kinds[w]} {KIND[w]}" for w in KIND if kinds[w]) + "." if n
         else "One case per mismatch the rules found."},
        {"label": "Credit at risk being followed up", "value": rupees(sum(risk, Decimal("0"))), "n": len(risk),
         "method": "Sum of the credit at risk on each case that has one, from the rule cards."},
        {"label": "Messages sent after a person approved", "value": f"{len(sent)}" + (f" in {', '.join(langs)}" if langs else ""),
         "n": len(sent), "method": "Counted from each case's sent messages; nothing goes out without an approval."},
        {"label": "Replies read", "value": str(replies), "n": replies,
         "method": "Shop and supplier replies recorded on the cases."},
        {"label": "Cases settled", "value": f"{settled} of {n}", "n": n,
         "method": "A case is settled when its last step is done: the bill matched, the reply settled it, or the CA decided."},
    ]
    source = ("This client's real files for the month" if real
              else "Demo: a sample shop with fictional data; replies are simulated")
    return {"period": period, "real": real, "source": source, "rows": rows, "cases": n}
