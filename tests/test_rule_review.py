"""Boundary cases across the six review-only compliance rules."""
from datetime import date

import pytest

from gstagent import rules_api
from gstagent.rules import RuleBook

book = RuleBook.load()
today = date(2026, 12, 13)


def test_review_flags_are_preserved():
    for name in ("gst.rcm_rent", "gst.time_bar", "msme.payment_due", "notice.reply_time",
                 "itc.blocked_17_5", "gst.gstr3b_lock"):
        assert all(c.verify_before_release for c in book.cards[name])


def test_edited_example_selects_historical_composition_window():
    inputs = dict(received_on="2024-12-05", paid_on="2024-12-05", rent="25000",
                  landlord_registered=False, shop_scheme="composition")
    result = rules_api.evaluate("gst.rcm_rent", today, inputs)
    assert result["version"] == 3 and result["value"]["tax"] is None
    assert result["value"]["itc_eligible"] is False
    assert "5AB" in result["citations"][0]


def test_rent_payment_and_invoice_dates_are_separate_from_receipt():
    inputs = dict(received_on="2026-10-31", paid_on="2026-11-15", invoice_issued_on="2026-11-02", rent="25000",
                  landlord_registered=False, shop_scheme="regular_monthly", ordinary_rent=True,
                  supplier_state="29", property_state="29")
    v = rules_api.evaluate("gst.rcm_rent", today, inputs)["value"]
    assert v["tax_point"] == date(2026, 11, 2) and v["self_invoice_by"] == date(2026, 11, 30)
    inputs["paid_on"] = "2026-11-01"
    assert rules_api.evaluate("gst.rcm_rent", today, inputs)["value"]["tax_point"] == date(2026, 11, 1)


def notice(form, **kw):
    return book.evaluate("notice.reply_time", today, form=form, issued_on="2026-11-02", check_date=today, **kw).value


def test_service_and_calendar_are_required():
    assert notice("REG-17", served_on="2026-11-04")["reply_by"] is None
    assert notice("REG-17", served_on="2026-11-04", calendar_due="2026-11-13")["reply_by"] == date(2026, 11, 13)
    assert notice("REG-17", served_on="2026-11-04", calendar_due="2026-11-08")["review"]
    assert notice("ASMT-10", served_on="2026-11-04")["reply_by"] is None
    assert notice("ASMT-10", served_on="2026-11-04", allowed_days=31)["review"]
    assert notice("ASMT-10", served_on="2026-11-04", stated_reply_by="2026-11-18")["reply_by"] == date(2026, 11, 18)
    assert notice("GST DRC 01B", stated_reply_by="2026-11-01")["reply_by"] is None


def payment(**kw):
    return book.evaluate("msme.payment_due", date(2027, 4, 18), supplier_kind="micro",
                         supplier_is_trader=False, check_date="2027-04-18", **kw).value


def test_acceptance_and_written_terms_must_be_established():
    assert payment(accepted_on="2026-10-01")["pay_by"] is None
    assert payment(delivered_on="2026-10-01", objected_on="2026-10-10", agreed_days=30)["pay_by"] is None
    assert payment(delivered_on="2026-10-01", objected_on="2026-10-17", agreed_days=30)["pay_by"] == date(2026, 10, 31)
    assert payment(accepted_on="2026-10-01", agreed_due="2026-12-01")["pay_by"] == date(2026, 11, 15)
    with pytest.raises(ValueError):
        payment(accepted_on="2026-10-01", agreed_days=-1)


def test_march_balance_can_still_be_paid_on_time():
    v = payment(accepted_on="2027-03-25", no_written_terms=True, paid_on="2027-04-05")
    assert v["pay_by"] == date(2027, 4, 9) and v["late"] is False


def test_unmatched_items_do_not_clear_gifts_or_personal_use():
    result = book.evaluate("itc.blocked_17_5", today, hsn="8302")
    assert result.value["eligible"] is None and "gifts" in result.explanation
    assert book.evaluate("itc.blocked_17_5", today, hsn="997133").value["maybe_blocked"]


def test_estimate_does_not_assert_portal_status():
    v = book.evaluate("gst.time_bar", today, due_date="2023-11-20", extended_due="2023-11-25", check_date=today).value
    assert v["last_day"] == date(2026, 11, 25) and "barred" not in v
    assert book.evaluate("gst.gstr3b_lock", today, period="122026", table="4(A)(3)").value["applies"] is False
