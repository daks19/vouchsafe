"""The bill review's checklist: every check with pass / fail / check / can't tell. Offline: recorded replies only."""

import json
from decimal import Decimal
from pathlib import Path

from gstagent import accuracy, ca_queue

F = Path(__file__).parent / "fixtures" / "bills"


def checks(name: str, seen=()):
    reply = (F / f"{name}.reply.json").read_text()
    r = ca_queue.process((F / f"{name}.png").read_bytes(), "image/png", call=lambda *_: reply, seen=list(seen))
    return r, {c["check"]: c for c in r.checks}


def test_a_clean_bill_passes_and_says_what_it_could_not_check():
    _, c = checks("nandi_missing_in_2b")
    assert [k for k in c] == ["fields", "date", "buyer", "gstin", "tax_split", "arithmetic", "duplicate", "hsn", "eway", "rate"]
    assert all(c[k]["result"] == "pass" for k in c if k != "date")
    assert c["date"]["result"] == "cant_tell"  # this recorded reply has no date-as-printed
    assert c["eway"]["why"] == "Value ₹17,110 is not over ₹50,000: no e-way bill needed." and c["eway"]["rule"] == "ewb.threshold@1"


def test_a_bill_sent_twice_fails_the_duplicate_check_and_a_big_one_asks_for_the_eway_bill():
    first, c = checks("chamundi_matches_2b")
    assert c["eway"]["result"] == "check" and "unless this state set a higher limit" in c["eway"]["why"]
    _, again = checks("chamundi_matches_2b", seen=[first.bill])
    assert again["duplicate"]["result"] == "fail"


def test_a_failed_check_leaves_the_ones_after_it_unchecked_not_passed():
    r, c = checks("kaveri_wrong_split")
    assert r.bill is None and c["tax_split"]["result"] == "fail"
    assert c["duplicate"]["result"] == c["rate"]["result"] == "cant_tell"
    assert c["eway"]["result"] == "pass"  # still answerable from the total and GSTIN read


def test_on_the_40_synthetic_photos_nothing_fails_and_the_eway_answer_matches_the_true_total():
    for b in accuracy.bills():
        rec = json.loads((accuracy.OUT / f"{b['name']}.reply.json").read_text())
        r = ca_queue.process((accuracy.OUT / f"{b['name']}.png").read_bytes(), "image/png",
                             call=lambda *_: json.dumps(rec["reply"]))
        got = {c["check"]: c["result"] for c in r.checks}
        assert "fail" not in got.values(), (b["name"], got)
        total = sum(Decimal(q) * Decimal(p) for _, _, q, p in b["items"]) * (1 + Decimal(b["rate"]) / 100)
        assert got["eway"] == ("pass" if total <= 50000 else "check"), (b["name"], total)
