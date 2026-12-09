"""Trace this bill: one case from the bill to the audit trail, each step with its source and a link.

Built only from what is already recorded: the books, GSTR-2B, the case's timeline and the Return pack lines
(`reconcile_api.itc_table`). Nothing is worked out here. A step is "done", "no" (it does not exist for this bill, and
that is the finding, e.g. no bill in the books for a W1 case) or "not_yet" (it may still happen).
"""

from __future__ import annotations

from urllib.parse import quote

from gstagent.language import LANGUAGES
from gstagent.models import BookEntry, PortalRecord
from gstagent.rules.logic import rupees
from gstagent.today import READ_AS

ASKED = ("shop.asked", "supplier.messaged")


def _dmy(iso: str) -> str:
    return "-".join(reversed(iso[:10].split("-")))


def _step(name: str, state: str, text: str, source: str, href: str | None = None, at: str | None = None) -> dict:
    return {"step": name, "state": state, "text": text, "source": source, "href": href, "at": at}


def _first(timeline: list[dict], *kinds: str) -> dict | None:
    return next((e for e in timeline if e["kind"] in kinds), None)


def steps(cid: str, workflow: str, facts: dict, timeline: list[dict], books: list[BookEntry],
          records: list[PortalRecord], photos: set[str], itc: list[dict]) -> list[dict]:
    """`books`: the bills this case is about (none for a W1 case). `records`: their GSTR-2B records. `photos`: bill ids
    with a photo in the bill inbox. `itc`: the Return pack lines."""
    timeline = sorted(timeline, key=lambda e: e["at"])
    out = []
    shot = [b for b in books if b.id in photos]
    out.append(_step("Bill photo", "done" if shot else "no" if workflow == "W1" else "not_yet",
                     f"Read from the photo of {', '.join(b.invoice_no for b in shot)}" if shot
                     else "The shop has no bill for this invoice" if workflow == "W1"
                     else "Entered from the purchase register; no photo in the bill inbox",
                     "Bill inbox", f"#bill/{shot[0].id}" if shot else "#bills"))
    out.append(_step("Purchase register", "done" if books else "no",
                     "; ".join(f"{b.invoice_no} dated {_dmy(b.invoice_date.isoformat())}, GST {rupees(b.tax)}" for b in books)
                     or "Not in the books", "The shop's purchase register", "#reconcile"))
    if workflow == "W3":
        e = _first(timeline, "portal.checked")
        out.append(_step("GST portal", "done" if e else "not_yet", e["summary"] if e else "Not checked yet",
                         "Supplier's registration on the portal (simulated)", None, e and e["at"]))
    else:
        out.append(_step("GSTR-2B", "done" if records else "no",
                         "; ".join(f"{r.inum} dated {_dmy(r.dt.isoformat())}, GST {rupees(r.tax)}" for r in records)
                         or "Not in the GSTR-2B downloaded for the period", "GSTR-2B as downloaded", "#reconcile"))
    if workflow in ("W1", "W2"):
        e = _first(timeline, *ASKED)
        ok = _first(timeline, "owner.approved")
        text = e["summary"] if e else "Waiting for the owner to approve the message" if not ok else "Not sent yet"
        if e and ok:
            text = f"Approved by the owner, then: {e['summary']}"
        out.append(_step("Question", "done" if e else "not_yet", text, "Case timeline", None, e and e["at"]))
    if workflow == "W1":
        e, read = _first(timeline, "shop.replied"), _first(timeline, "reply.understood")
        lang = LANGUAGES.get(facts.get("lang") or "", "their language")
        text = (f"{facts.get('to') or 'The shop'} replied in {lang}: “{e['summary']}”"
                + (f", read as “{READ_AS.get(read['summary'], read['summary'])}”" if read else "")) if e else "No reply yet"
        out.append(_step("Reply", "done" if e else "not_yet", text, "Case timeline", None, e and e["at"]))
    if workflow == "W2":
        checks = [e for e in timeline if e["kind"] == "portal.checked"]
        out.append(_step("Supplier's correction", "done" if checks else "not_yet",
                         "; ".join(e["summary"] for e in checks) or "GSTR-2B not checked again yet",
                         "Portal checks after the message", None, checks[-1]["at"] if checks else None))
    decided, closed = _first(timeline, "ca.decided"), _first(timeline, "case.closed")
    if decided:
        ims = _first(timeline, "ims.ca_saved")
        out.append(_step("CA decision", "done", (closed or decided)["summary"] + (f" (IMS: {ims['summary']})" if ims else ""),
                         "Case timeline", None, decided["at"]))
    elif closed:
        out.append(_step("CA decision", "no", f"Not needed: {closed['summary']}", "Case timeline", None, closed["at"]))
    else:
        h = _first(timeline, "ca.handoff")
        out.append(_step("CA decision", "not_yet", "Handed to the CA, waiting for the decision" if h else "Not handed to the CA yet",
                         "Case timeline", None, h and h["at"]))
    invoices = {b.invoice_no for b in books} | {r.inum for r in records}
    lines = [(row["line"], x) for row in itc for x in row["list"]
             if x["case_id"] == cid or (row["kind"] == "ready" and x["invoice_no"] in invoices)]
    by_line: dict[str, list[dict]] = {}
    for name, x in lines:
        by_line.setdefault(name, []).append(x)
    gst = lambda xs: sum((x["held"] or x["book_gst"] or 0 for x in xs), 0)  # the line's own figure, as the pack shows it
    out.append(_step("Return pack", "done" if lines else "not_yet",
                     "; ".join(f"{name}: {', '.join(x['invoice_no'] for x in xs)} (GST {rupees(gst(xs))})"
                               for name, xs in by_line.items()) or "Not in a Return pack line yet",
                     "Return pack (this period)", "#return-pack"))
    n = len(timeline)
    out.append(_step("Audit trail", "done" if timeline else "not_yet", f"{n} event{'' if n == 1 else 's'}, each chained to the one before",
                     "Audit trail", f"#audit?case={quote(cid, safe='')}", timeline[-1]["at"] if timeline else None))
    return out
