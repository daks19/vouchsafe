"""One name and one figure for each money total (gstagent.credit), on the sample shop before anyone acts."""

from decimal import Decimal

from fastapi.testclient import TestClient

from gstagent import credit, dashboard
from gstagent.mock_gstn.app import app as mock_app


def client():
    TestClient(mock_app).post("/mock-gstn/reset")
    return TestClient(dashboard.make_app(lang="ta-IN"))


def D(x):
    return Decimal(x)


def test_each_total_has_one_figure():
    m = client().get("/api/money").json()
    assert (m["ready"]["bills"], D(m["ready"]["gst"])) == (30, D("161820.50"))
    assert (m["as_filed"]["bills"], D(m["as_filed"]["gst"])) == (1, D("8100.00"))
    assert (m["held"]["bills"], D(m["held"]["gst"])) == (7, D("27477.00"))
    assert [(k["kind"], k["bills"], D(k["gst"])) for k in m["held"]["by_kind"]] == [
        ("not_reported", 3, D("9810.00")), ("amount_differs", 1, D("1620.00")), ("cancelled", 3, D("16047.00"))]
    tsw = m["held"]["by_kind"][1]["list"][0]
    assert (tsw["invoice_no"], D(tsw["book_gst"]), D(tsw["gstr2b_gst"]), D(tsw["held"])) == \
        ("TSW/1489", D("9720.00"), D("8100.00"), D("1620.00"))
    cp = m["portal_only"]["list"][0]
    assert (cp["invoice_no"], D(cp["gstr2b_gst"]), D(cp["value"]), cp["book_gst"]) == ("CP/7781", D("11160.00"), D("73160.00"), None)
    assert (m["duplicates"]["bills"], m["duplicates"]["list"][0]["invoice_no"], D(m["duplicates"]["gst"])) == \
        (1, "SGT/1088", D("3285.00"))
    assert D(m["at_stake"]) == D("38637.00")


def test_every_book_rupee_is_counted_once():
    m = client().get("/api/money").json()
    books = D(m["ready"]["gst"]) + sum(D(k["book_gst"]) for k in m["held"]["by_kind"]) + D(m["duplicates"]["gst"])
    held_note = D(m["credit_notes"]["waiting"]["list"][0]["held"])  # HF/CN/07 waits on its credit-note case
    assert books + held_note == D("200832.50")  # the purchase register's GST (Reconciliation's total)
    tsw = m["held"]["by_kind"][1]
    assert D(m["as_filed"]["gst"]) + D(tsw["gst"]) == D(tsw["book_gst"])


def test_at_stake_is_the_sum_of_the_case_stakes():
    c = client()
    m = c.get("/api/money").json()
    cases = c.get("/api/cases").json()["cases"]
    assert set(m["stake_by_case"]) == {x["case_id"] for x in cases if x["stake"]}
    assert D(m["at_stake"]) == sum(D(v) for v in m["stake_by_case"].values())


def test_a_closed_case_is_no_longer_at_stake():
    c = client()
    cid = "W2:B029"  # the supplier files GSTR-1A on the first day: the credit moves to a later month
    run = c.get("/api/cases").json()["run"]
    c.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": c.get(f"/api/cases/{cid}").json()["waiting"]["sha256"]})
    c.post(f"/api/cases/{cid}/day", json={"run": run})
    m = c.get("/api/money").json()
    assert cid not in m["stake_by_case"] and D(m["at_stake"]) == D("38637.00") - D("4320.00")
    assert [x["invoice_no"] for x in m["later"]["list"]] == ["BE/6074"]


def test_jsonable_turns_every_decimal_into_text():
    assert credit.jsonable({"a": [Decimal("1.50")], "b": {"c": Decimal("2")}}) == {"a": ["1.50"], "b": {"c": "2"}}
