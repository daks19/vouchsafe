"""The 40-bill accuracy set: the known answers are self-consistent, and scoring sorts reads correctly."""

import json

from gstagent import accuracy, data, extract
from gstagent.rules import RuleBook


def _read(values: dict):
    return extract.read_bill(b"", "image/png", call=lambda *_: json.dumps(
        {k: {"value": v, "confidence": 0.95} for k, v in values.items()}))


def test_every_known_answer_passes_the_validators():
    profile, rules = data.load_profile(), RuleBook.load()
    bs = accuracy.bills()
    assert len(bs) == 40 and len({b["gstin"] for b in bs}) == 40
    assert sum(int(b["date"][-2:]) <= 12 for b in bs) == 20  # half the dates could be misread month first
    for b in bs:
        assert accuracy.score(b, _read(accuracy.truth(b)), b"x", profile, rules)["outcome"] == "correct", b["name"]


def test_wrong_null_and_slipped_through():
    profile, rules = data.load_profile(), RuleBook.load()
    b = accuracy.bills()[0]
    t = accuracy.truth(b)
    r = accuracy.score(b, _read({**t, "invoice_no": t["invoice_no"] + "1", "hsn": None}), b"x", profile, rules)
    assert r["fields"]["invoice_no"] == "wrong" and r["fields"]["hsn"] == "unclear"
    assert r["outcome"] == "slipped through"  # no validator can know the invoice number is wrong
    r = accuracy.score(b, _read({**t, "taxable_value": "1.00"}), b"x", profile, rules)
    assert r["outcome"] == "caught" and "arithmetic" in r["checks"]


def test_the_hard_set_is_harder_and_its_answers_still_pass():
    profile, rules = data.load_profile(), RuleBook.load()
    hard = accuracy.bills(hard=True)
    assert len(hard) == 40 and all(b["name"].startswith("hard_") for b in hard)
    assert all(b["blur"] >= 1.4 and b["dark"] >= 50 for b in hard)
    assert any(b["fade"] for b in hard) and any(b["fold"] for b in hard)
    for b in hard[:5]:
        assert accuracy.score(b, _read(accuracy.truth(b)), b"x", profile, rules)["outcome"] == "correct"


def test_the_report_puts_silent_errors_beside_the_baseline():
    profile, rules = data.load_profile(), RuleBook.load()
    b = accuracy.bills()[0]
    t = accuracy.truth(b)
    wrong = _read({**t, "invoice_no": t["invoice_no"] + "1"})
    ours = [accuracy.score(b, wrong, b"x", profile, rules)]
    base = [accuracy.baseline_outcome(b, wrong)]
    text = accuracy.report(ours, accuracy.Counter({"test": 1}), base)
    assert "**Silent errors**" in text and "with no checks 1/1" in text and "plain one-prompt reader" in text
