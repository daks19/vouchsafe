from decimal import Decimal

from fastapi.testclient import TestClient

from gstagent import dashboard, guard
from gstagent.cash_line import cash_line
from gstagent.mock_gstn.app import app as mock_app


def test_nothing_held_says_nothing():
    assert cash_line(Decimal("0")) is None and cash_line(Decimal("-1")) is None


def test_the_line_names_the_figure_and_its_assumption():
    text = cash_line(Decimal("2820.5"))
    assert text == ("₹2,820.50 more to pay in cash this month while these bills wait, "
                    "if your GST due is more than the credit you can use.")
    assert guard.check(text, [Decimal("2820.5"), "₹2,820.50"]).ok


def test_money_carries_the_line_for_the_held_figure():
    TestClient(mock_app).post("/mock-gstn/reset")
    m = TestClient(dashboard.make_app(lang="ta-IN")).get("/api/money").json()
    assert m["cash_line"] == cash_line(Decimal(m["held"]["gst"]))
    assert m["cash_line"] and m["cash_line"].startswith("₹")
