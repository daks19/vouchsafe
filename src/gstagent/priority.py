"""Case order: plain arithmetic, no AI. Waiting on you, then the most credit at stake, then the nearest last day to claim."""
from __future__ import annotations

from datetime import date

from gstagent.rules.logic import rupees

YOU = {"waiting_approval", "waiting_ca", "needs_retry"}
DONE = {"resolved", "declined"}


def _days(n: int, word: str = "day") -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def order(rows: list[dict], due_3b: date | None, today: date) -> list[dict]:
    """rows carry status, title, stake_amount (Decimal | None), claim_by (date | None). Returns copies with rank and why_first."""
    def key(r):
        group = 0 if r["status"] in YOU else 2 if r["status"] in DONE else 1
        claim = (r["claim_by"] - today).days if r["claim_by"] else 10**6
        return (group, -(r["stake_amount"] or 0), claim, r["title"])

    out = []
    for rank, r in enumerate(sorted(rows, key=key)):
        if r["status"] in DONE:
            why = "Closed"
        else:
            parts = [f"{rupees(r['stake_amount'])} at stake" if r["stake_amount"] else "No credit at stake"]
            if due_3b:
                d = (due_3b - today).days
                parts.append("GSTR-3B due today" if d == 0 else f"GSTR-3B due in {_days(d)}" if d > 0
                             else f"GSTR-3B was due {_days(-d)} ago")
            if r["claim_by"] and 0 <= (r["claim_by"] - today).days <= 60:
                parts.append(f"last day to claim {r['claim_by']:%d-%m-%Y}")
            why = " · ".join(parts)
        out.append({**r, "rank": rank, "why_first": why})
    return out
