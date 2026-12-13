"""The bill review's checklist: every check with pass / fail / check / can't tell. Offline: recorded replies only."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from gstagent import accuracy, bill_checks, ca_queue

F = Path(__file__).parent / "fixtures" / "bills"


def checks(name: str, seen=()):
    reply = (F / f"{name}.reply.json").read_text()
    r = ca_queue.process((F / f"{name}.png").read_bytes(), "image/png", call=lambda *_: reply, seen=list(seen))
    return r, {c["check"]: c for c in r.checks}


def test_a_clean_bill_passes_and_says_what_it_could_not_check():
    _, c = checks("nandi_missing_in_2b")
    assert [k for k in c] == ["fields", "date", "buyer", "gstin", "tax_split", "arithmetic", "duplicate", "hsn", "eway", "rate",
                              "hsn_rate", "blocked", "lines", "line_total", "words"]
    assert all(c[k]["result"] == "pass" for k in c if k != "blocked")
    assert c["blocked"]["result"] == "cant_tell"
    assert "Eligibility unverified" in c["blocked"]["why"]
    assert c["eway"]["why"] == "Value ₹17,110 is not over ₹50,000: no e-way bill needed." and c["eway"]["rule"] == "ewb.threshold@1"


def test_a_reply_recorded_without_the_newer_fields_says_nothing_about_them():
    reply = json.loads((F / "nandi_missing_in_2b.reply.json").read_text())
    for k in ("invoice_date_printed", "item_lines", "amount_in_words"):
        reply.pop(k, None)
    r = ca_queue.process((F / "nandi_missing_in_2b.png").read_bytes(), "image/png", call=lambda *_: json.dumps(reply))
    c = {x["check"]: x["result"] for x in r.checks}
    assert c["date"] == "cant_tell" and not {"lines", "line_total", "words"} & set(c)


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


# the photos and their live replies are made by `python -m gstagent.accuracy` and are not in the repo
@pytest.mark.skipif(not (accuracy.OUT / "acc_40.reply.json").exists(), reason="run gstagent.accuracy first")
def test_on_the_40_synthetic_photos_nothing_fails_on_a_bill_that_was_read_right():
    misread = {r["bill"] for r in json.loads((accuracy.OUT / "results.json").read_text()) if r["wrong"]}
    for b in accuracy.bills():
        if b["name"] in misread:
            continue  # a failed check is what should happen there
        rec = json.loads((accuracy.OUT / f"{b['name']}.reply.json").read_text())
        r = ca_queue.process((accuracy.OUT / f"{b['name']}.png").read_bytes(), "image/png",
                             call=lambda *_: json.dumps(rec["reply"]))
        got = {c["check"]: c["result"] for c in r.checks}
        assert "fail" not in got.values(), (b["name"], got)
        total = sum(Decimal(q) * Decimal(p) for _, _, q, p in b["items"]) * (1 + Decimal(b["rate"]) / 100)
        assert got["eway"] == ("pass" if total <= 50000 else "check"), (b["name"], total)


def test_an_amount_in_words_becomes_a_number_or_nothing():
    words = bill_checks.words_amount
    assert words("Rupees Seventeen Thousand One Hundred Ten Only") == 17110
    assert words("INR One Crore Two Lakh Three Thousand Four Hundred and Five only") == 10203405
    assert words("Seventy-three thousand, one hundred sixty rupees only.") == 73160
    assert words("Rupees Twenty and Eighty Paise Only") == Decimal("20.80")
    assert words("Rupees Twenty Thousnd Only") is None and words("बीस हज़ार रुपये") is None and words("Only") is None


def lines_and_words(**printed):
    """The nandi bill (120 x 62.50 and 40 x 175, total 17,110) with the item rows and words as given."""
    reply = json.loads((F / "nandi_missing_in_2b.reply.json").read_text())
    given = {"item_lines": "120|62.50|7500.00;40|175.00|7000.00",
             "amount_in_words": "Rupees Seventeen Thousand One Hundred Ten Only", **printed}
    reply.update({k: {"value": v, "confidence": 0.95} for k, v in given.items()})
    r = ca_queue.process((F / "nandi_missing_in_2b.png").read_bytes(), "image/png", call=lambda *_: json.dumps(reply))
    return {c["check"]: c for c in r.checks}


def test_item_rows_and_words_that_agree_with_the_bill_pass():
    c = lines_and_words()
    assert [c[k]["result"] for k in ("lines", "line_total", "words")] == ["pass", "pass", "pass"]


def test_a_row_that_does_not_multiply_and_words_for_another_amount_fail():
    c = lines_and_words(item_lines="120|62.50|7500.00;40|175.00|7100.00",
                        amount_in_words="Rupees Seventy One Thousand Ten Only")
    assert c["lines"]["result"] == "fail" and "Row 2" in c["lines"]["why"] and "₹7,100" in c["lines"]["why"]
    assert c["line_total"]["result"] == "check"  # a discount or freight before tax can explain it: someone looks
    assert c["words"]["result"] == "fail" and "₹71,010" in c["words"]["why"] and "₹17,110" in c["words"]["why"]


def test_unread_rows_or_words_are_cant_tell_never_a_pass():
    c = lines_and_words(item_lines=None, amount_in_words="some scribble")
    assert [c[k]["result"] for k in ("lines", "line_total", "words")] == ["cant_tell"] * 3
    assert lines_and_words(item_lines="120|62.50")["lines"]["result"] == "cant_tell"


def rate_fits(**printed):
    reply = json.loads((F / "nandi_missing_in_2b.reply.json").read_text())  # HSN 8302 and 7318, both 18%
    reply.update({k: {"value": v, "confidence": 0.95} for k, v in printed.items()})
    r = ca_queue.process((F / "nandi_missing_in_2b.png").read_bytes(), "image/png", call=lambda *_: json.dumps(reply))
    return next(c for c in r.checks if c["check"] == "hsn_rate")


def test_the_rate_is_checked_against_the_hsn_code_only_where_the_schedule_was_read():
    assert rate_fits()["result"] == "pass" and rate_fits()["rule"] == "gst.hsn_rate@1"
    wrong = rate_fits(rate="5", rates="5", cgst="362.50", sgst="362.50", total="15225.00")
    assert wrong["result"] == "check" and "8302" in wrong["why"] and "18%" in wrong["why"] and "5%" in wrong["why"]
    assert rate_fits(hsn="9999")["result"] == "cant_tell"  # not in the table: no guess
    assert rate_fits(hsn="8302", invoice_date="2025-09-01", invoice_date_printed="01-09-2025")["result"] == "cant_tell"


def test_two_corrections_from_the_official_texts():
    rules = ca_queue.RuleBook.load()
    # the 28% schedule was removed from 01-02-2026 (Notification 19/2025-Central Tax (Rate))
    assert rules.evaluate("gst.rate_check", date(2026, 10, 5), rate="28").value["category"] == "non_standard_review"
    assert rules.evaluate("gst.rate_check", date(2026, 1, 5), rate="28").value["category"] == "special_review"
    # rule 37A was inserted by Notification 26/2022-Central Tax, not 38/2023
    r = rules.evaluate("itc.rule_37a", date(2026, 12, 20), invoice_date=date(2025, 8, 12), supplier_3b_filed_by_cutoff=False,
                       check_date=date(2026, 12, 20))
    assert r.version == 2 and "26/2022" in r.citations[0]


def test_a_caterers_bill_is_flagged_for_section_17_5_and_the_credit_is_not_removed():
    r, c = checks("hebbal_staff_lunch")
    assert c["blocked"]["result"] == "check" and "17(5)(b)(i)" in c["blocked"]["why"]
    assert c["blocked"]["rule"] == "itc.blocked_17_5@2" and r.bill is not None  # the bill is still read and accepted


def test_a_bill_with_no_code_read_cant_tell_for_17_5():
    reply = json.loads((F / "nandi_missing_in_2b.reply.json").read_text())
    reply["hsn"] = {"value": None, "confidence": 0.0}
    r = ca_queue.process((F / "nandi_missing_in_2b.png").read_bytes(), "image/png", call=lambda *_: json.dumps(reply))
    assert {x["check"]: x["result"] for x in r.checks}["blocked"] == "cant_tell"
