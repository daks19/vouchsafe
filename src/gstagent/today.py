"""The CA's Today page: what needs the CA now across every client, the next GSTR-3B dates, the latest replies.

Built from the portfolio rows (every client, with counts) and the case views of clients already opened (details).
Every figure comes from the case facts or the `gst.filing_calendar` rule card; reason lines are fixed templates, no AI.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from urllib.parse import quote

from gstagent import portfolio
from gstagent.agent.graph import _dd
from gstagent.rules.logic import rupees

WEEK = 7
WHY = {  # what the mismatch is, in a few words (the matcher's statuses)
    "W1": "on the GST portal, no bill in the books",
    "missing_in_2b": "bill in the books, the supplier hasn't reported it in GSTR-2B",
    "amount_mismatch": "the supplier reported a different amount",
    "duplicate_in_books": "the same bill is in the books twice",
}


def link(client_id: int, case_id: str) -> str:
    """The page address that opens this case (the demo's one client is 0)."""
    return f"#case/{client_id}/{quote(case_id, safe='')}"


def reason(v: dict, status: str) -> str:
    """One line: what the CA must do, and why."""
    f, w = v["facts"], v.get("waiting") or {}
    why = WHY["W1"] if v["workflow"] == "W1" else WHY.get(f.get("problem"), "the books and the portal differ")
    if v["workflow"] == "W3":
        why = f"supplier's GSTIN cancelled from {_dd(f['effective_from'])}" if f.get("effective_from") \
            else "supplier's GSTIN cancelled"
    if status == "needs_retry":
        return "A step failed: open the case and press Try again."
    if status == "waiting_ca":
        return f"Your decision: {why}."
    if status == "waiting_approval":
        what = f"the message to {w['to']}" if w.get("action") == "message" else {"ca_handoff": "the hand-off to the CA"}.get(w.get("action"), (w.get("action") or "").replace("_", " "))
        return f"Approve {what}: {why}."
    if status == "waiting_reply":
        return f"Asked {w.get('from') or f.get('to')}: {why}."
    return f"Waiting for the supplier to fix it: {why}."


def action(v: dict, status: str) -> str:
    """The button's words: what the person finds on opening the case."""
    wf, w = v["workflow"], v.get("waiting") or {}
    replied = any(e["kind"] in ("shop.replied", "owner.replied") for e in v["timeline"])
    if status == "needs_retry":
        return "Try the step again"
    if status in ("waiting_ca", "waiting_approval"):
        if wf == "W3":
            return "Review evidence"
        if wf == "W1" and replied:
            return "Review shop reply"
        if wf == "W4":  # a credit note: the owner is asked what it was for, then the CA decides in IMS
            return "Decide the credit note" if status == "waiting_ca" or replied else "Review owner question"
        if status == "waiting_ca":
            return "Check amounts" if v["facts"].get("problem") == "amount_mismatch" else "Check missing bill"
        if w.get("action") == "ca_handoff":
            return "Review hand-off"
        return "Review question" if wf == "W1" else "Review supplier message"
    return "See the question" if status == "waiting_reply" else "See portal checks"


def item(client: dict, v: dict, status: str) -> dict:
    """One case for the Today page: who, which bill, how much, why, and the link that opens it. `amount` is the
    exact Decimal as text (JSON would turn a Decimal into a float)."""
    f = v["facts"]
    money, label = (Decimal(f["value"]), "invoice value") if v["workflow"] == "W1" and f.get("value") \
        else (Decimal(f["at_risk"]), "credit at risk") if f.get("at_risk") else (None, None)
    cid = client.get("client_id", 0)
    return {"client": client["name"], "client_id": cid, "case_id": v["case_id"], "workflow": v["workflow"],
            "status": status, "waits_on": portfolio.WAITING_ON.get(status, "you"),
            "supplier": f.get("supplier"), "invoice_no": f.get("invoice_no"),
            "amount": str(money) if money is not None else None, "amount_label": label, "amount_text": rupees(money) if money is not None else None,
            "reason": reason(v, status), "days_left": client["days_left"], "link": link(cid, v["case_id"]),
            "language": client.get("language"), "action": action(v, status), "period": client.get("period")}


# how a reply was read, in the words the case page uses (frontend caseWords.js READ_AS)
READ_AS = {"arrived": "arrived", "still_coming": "still coming", "never_ordered": "never ordered",
           "partly_arrived": "only part came", "returned": "sent back", "other_branch": "another branch",
           "discount": "a discount", "not_known": "not known to the owner", "unclear": "unclear"}


def replies(client: dict, v: dict, voice: list[str]) -> list[dict]:
    """The case's replies from the shop and the supplier, with how each was read."""
    out, tl = [], v["timeline"]
    for i, e in enumerate(tl):
        if e["kind"] in ("shop.replied", "owner.replied"):
            read = next((x["summary"] for x in tl[i + 1:] if x["kind"] == "reply.understood"), None)
            how = ("voice note, turned into text; " if e["summary"] in voice else "") + \
                  (f"read as “{READ_AS.get(read, read)}”" if read else "not read yet")
            out.append({"from": v["facts"].get("to") or "the shop", "role": "owner" if e["kind"] == "owner.replied" else "shop",
                        "said": e["summary"], "how": how,
                        "at": e["at"]})
        elif e["kind"] == "supplier.replied":
            out.append({"from": v["facts"].get("supplier") or "the supplier", "role": "supplier",
                        "said": e["summary"], "how": "kept on the case for you to read; not read by AI", "at": e["at"]})
    return [{**r, "client": client["name"], "case_id": v["case_id"], "supplier": v["facts"].get("supplier"),
             "invoice_no": v["facts"].get("invoice_no"), "link": link(client.get("client_id", 0), v["case_id"])} for r in out]


def deadlines(clients: list[dict], today: date, n: int = 3) -> list[dict]:
    """The next `n` GSTR-3B dates across clients (the period being worked on first, even if already past)."""
    due: dict[date, list[str]] = {}
    # a client that opens gets its own return pack link; a counted-only one (the demo's fictional rows) gets none
    links = {c["name"]: f"#return-pack?client={c['client_id']}" for c in clients if c.get("link") and "client_id" in c}
    for c in clients:
        mm, yyyy = int(c["period"][:2]), int(c["period"][2:])
        for k in range(4):  # this period and the next three months (a QRMP quarter repeats the same date)
            m, y = (mm - 1 + k) % 12 + 1, yyyy + (mm - 1 + k) // 12
            d = portfolio.gstr3b_due(c["scheme"], c["state_code"], f"{m:02d}{y}")
            if d and (k == 0 or d >= today) and c["name"] not in due.get(d, []):
                due.setdefault(d, []).append(c["name"])
    return [{"date": d.isoformat(), "days_left": (d - today).days, "clients": sorted(names), "rule": "gst.filing_calendar",
             "links": {x: links[x] for x in names if x in links}}
            for d, names in sorted(due.items())[:n]]


def build(clients: list[dict], opened: list[tuple[dict, list[tuple[dict, str, list[str]]]]], today: date) -> dict:
    """`clients`: portfolio rows. `opened`: for each client already opened, its row and its cases as
    (agent view with notes in the timeline, status, voice replies). Unopened clients are counted, never read."""
    cases = [item(c, v, st) for c, vs in opened for v, st, _ in vs if st not in portfolio.DONE]
    detailed = {c["name"] for c, _ in opened}
    counts = {k: sum((c["waiting"] or {}).get(k, 0) for c in clients) for k in ("you", "shop", "supplier")}
    heard = sorted((r for c, vs in opened for v, _, voice in vs for r in replies(c, v, voice)),
                   key=lambda r: r["at"], reverse=True)
    week = [c["name"] for c in clients if c["days_left"] is not None and 0 <= c["days_left"] <= WEEK]
    return {
        "as_of": datetime.now(timezone.utc).isoformat(timespec="seconds"), "today": today.isoformat(),
        # soonest GSTR-3B first, then the most money, then the client's name
        "needs_you": sorted((x for x in cases if x["waits_on"] == "you"),
                            key=lambda x: (x["days_left"] if x["days_left"] is not None else 10**6,
                                           -Decimal(x["amount"] or 0), x["client"])),
        "openable": sum(1 for x in cases if x["waits_on"] == "you"),
        "scope": {"clients": len(clients), "counted_only": len([c for c in clients if c["name"] not in detailed])},
        "waiting": [x for x in cases if x["waits_on"] != "you"],
        # clients whose cases are only counted: the demo's fictional ones, or a real client not opened yet
        "counted_only": [c for c in clients if c["name"] not in detailed],
        "tiles": {"needs_you": counts["you"], "due_this_week": len(week), "waiting_shop": counts["shop"],
                  "waiting_supplier": counts["supplier"]},
        "due_this_week": week,
        "deadlines": deadlines(clients, today),
        "replies": heard[:8],
    }
