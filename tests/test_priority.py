from datetime import date
from decimal import Decimal

from gstagent import priority

T = date(2026, 11, 19)
DUE = date(2027, 1, 22)


def row(status, stake, title="X", claim_by=None):
    return {"status": status, "title": title, "stake_amount": Decimal(stake) if stake else None, "claim_by": claim_by}


def test_waiting_on_you_first_then_most_at_stake():
    out = priority.order([row("waiting_reply", "900", "A"), row("waiting_approval", "100", "B"),
                          row("waiting_ca", "5000", "C")], DUE, T)
    assert [r["title"] for r in out] == ["C", "B", "A"]
    assert [r["rank"] for r in out] == [0, 1, 2]


def test_reason_names_the_stake_and_the_return():
    [r] = priority.order([row("waiting_ca", "5417.50")], DUE, T)
    assert r["why_first"] == "₹5,417.50 at stake · GSTR-3B due in 64 days"


def test_a_close_claim_deadline_is_added_a_far_one_is_not():
    near, far = priority.order([row("waiting_ca", "10", "N", date(2026, 11, 30)),
                                row("waiting_ca", "5", "F", date(2027, 11, 30))], DUE, T)
    assert near["why_first"].endswith(" · last day to claim 30-11-2026")
    assert "claim" not in far["why_first"]


def test_no_stake_and_closed():
    a, b = priority.order([row("waiting_reply", None, "A"), row("resolved", "50", "B")], None, T)
    assert a["why_first"] == "No credit at stake"
    assert b["why_first"] == "Closed"


def test_the_return_due_today_and_past():
    [r] = priority.order([row("waiting_ca", "1")], T, T)
    assert r["why_first"].endswith("GSTR-3B due today")
    [r] = priority.order([row("waiting_ca", "1")], date(2026, 11, 18), T)
    assert r["why_first"].endswith("GSTR-3B was due 1 day ago")
