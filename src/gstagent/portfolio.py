"""The CA's clients in one list: who each client's cases wait on, and the next GSTR-3B date from the rule card.

Statuses are the dashboard's case statuses (`/api/cases`). "You" is the CA or owner pressing a button; the shop and
the supplier are people outside. Sorting puts clients that need you first, then the nearest deadline.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path

from gstagent.agent.graph import RULES

SAMPLE_CLIENTS = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "portfolio.json"
WAITING_ON = {"waiting_approval": "you", "waiting_ca": "you", "needs_retry": "you",
              "waiting_reply": "shop", "waiting_supplier": "supplier"}
DONE = ("resolved", "declined")
TYPES = ("W1", "W2", "W3")
PRIORITIES = ("overdue", "this_week", "needs_you", "waiting", "clear", "unopened")  # most urgent first
SOON = 7  # days: "due this week"


def gstr3b_due(scheme: str, state_code: str, period: str) -> date | None:
    """The GSTR-3B that covers `period` (MMYYYY): the month's own, or the quarter's for QRMP (gst.filing_calendar)."""
    mm, yyyy = int(period[:2]), int(period[2:])
    if scheme == "regular_qrmp":
        mm = -(-mm // 3) * 3  # the quarter's last month: its GSTR-3B covers the whole quarter
    return RULES.evaluate("gst.filing_calendar", date(yyyy, mm, 1), scheme=scheme, state_code=state_code,
                          period=f"{mm:02d}{yyyy}").value.get("gstr3b")


def row(name: str, statuses: list[str] | None, scheme: str, state_code: str, period: str, today: date,
        workflows: list[str] | None = None, **extra) -> dict:
    """One client's line. `statuses` None means its cases aren't loaded yet (nothing is counted, nothing is guessed).
    `workflows` (same order as `statuses`) gives each case's type; open cases are counted per type."""
    due = gstr3b_due(scheme, state_code, period)
    out = {"name": name, "period": period, "scheme": scheme, "state_code": state_code,
           "gstr3b_due": due.isoformat() if due else None, "days_left": (due - today).days if due else None, **extra}
    out.setdefault("link", None)  # where the client opens; None: counted only, nothing to open
    if statuses is None:
        return {**out, "cases": None, "waiting": None, "resolved": None, "open_by_type": None, "priority": "unopened",
                "why": WHY["unopened"]}
    c = Counter(WAITING_ON.get(s, "done" if s in DONE else "you") for s in statuses)
    types = Counter(w for w, s in zip(workflows or [], statuses) if s not in DONE)
    out = {**out, "cases": len(statuses), "resolved": c["done"], "open_by_type": {w: types[w] for w in TYPES},
           "waiting": {"you": c["you"], "shop": c["shop"], "supplier": c["supplier"]}}
    p = priority(out)
    return {**out, "priority": p, "why": why(p, out)}


WHY = {"unopened": "Not opened since the server restarted", "clear": "No open cases"}


def why(p: str, r: dict) -> str:
    """One fixed line saying why the client has this priority (no AI)."""
    you, others, days = r["waiting"]["you"], r["waiting"]["shop"] + r["waiting"]["supplier"], r["days_left"]
    n = lambda k, w: f"{k} {w}{'' if k == 1 else 's'}"
    needs = f"{n(you, 'case')} {'needs' if you == 1 else 'need'} you"
    if p == "overdue":
        y, m, d = r["gstr3b_due"].split("-")
        return f"GSTR-3B was due {d}-{m}-{y}; {needs}"
    if p == "this_week":
        return f"GSTR-3B due {'today' if days == 0 else 'in ' + n(days, 'day')}; {needs}"
    if p == "needs_you":
        return needs
    if p == "waiting":
        return f"{n(others, 'case')} {'waits' if others == 1 else 'wait'} on the shop or suppliers"
    return WHY["clear"]


def priority(r: dict) -> str:
    """How soon the CA should look: their cases with the GSTR-3B past due, due within a week, or not yet; else
    the cases wait on others, or nothing is open."""
    you, days = r["waiting"]["you"], r["days_left"]
    if you and days is not None and days < 0:
        return "overdue"
    if you and days is not None and days <= SOON:
        return "this_week"
    if you:
        return "needs_you"
    return "waiting" if r["waiting"]["shop"] + r["waiting"]["supplier"] else "clear"


def board(rows: list[dict]) -> dict:
    """The figures above the portfolio list: the tiles, open cases per type across clients, clients per priority."""
    opened = [r for r in rows if r["waiting"] is not None]
    by_type = Counter()
    for r in opened:
        by_type.update(r["open_by_type"])
    pri = Counter(r["priority"] for r in rows)
    return {"tiles": {"clients": len(rows), "need_you": sum(r["waiting"]["you"] > 0 for r in opened),
                      "overdue": pri["overdue"], "open_cases": sum(by_type.values()),
                      "not_opened": len(rows) - len(opened)},
            "by_type": [{"key": w, "count": by_type[w]} for w in TYPES],
            "by_priority": [{"key": p, "count": pri[p]} for p in PRIORITIES if p != "unopened" or pri[p]]}


def ranked(rows: list[dict]) -> list[dict]:
    """Clients needing you first (most cases first), then the nearest GSTR-3B; unloaded clients after those."""
    def key(r):
        you = (r["waiting"] or {}).get("you", 0)
        return (r["waiting"] is None, you == 0, r["days_left"] if r["days_left"] is not None else 10**6, -you, r["name"])
    return sorted(rows, key=key)


def sample_clients(period: str, today: date) -> list[dict]:
    """The demo's other clients: fictional shops with fixed case statuses, so the CA's view isn't a list of one."""
    return [row(c["name"], c["statuses"], c["scheme"], c["state_code"], period, today, c["workflows"], city=c["city"],
                lang=c["lang"], sample=True) for c in json.loads(SAMPLE_CLIENTS.read_text())]
