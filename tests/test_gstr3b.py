"""The GSTR-3B draft: Table 4(A)(5) is the Return pack's Ready to claim; nothing else is guessed; nothing is filed."""

from decimal import Decimal

from fastapi.testclient import TestClient

from gstagent import dashboard


def test_table_4_equals_the_return_pack_and_every_other_line_says_what_it_needs():
    with TestClient(dashboard.make_app()) as c:
        d, money = c.get("/api/gstr3b").json(), c.get("/api/money").json()
        rows = {r["code"]: r for r in d["table4"]}
        a5, ready = rows["4(A)(5)"], money["ready"]
        assert (a5["igst"], a5["cgst"], a5["sgst"]) == (ready["igst"], ready["cgst"], ready["sgst"])
        assert Decimal(a5["total"]) == Decimal(ready["gst"]) == Decimal("161820.50")  # the Return pack's figure
        assert len(a5["bills"]) == ready["bills"] == 30
        assert rows["4(C)"]["total"] == a5["total"] and "before" in rows["4(C)"]["source"]
        unknown = [r for r in d["table4"] if r["code"] not in ("4(A)(5)", "4(C)")]
        assert all(r["total"] is None and r["source"] for r in unknown)  # no figure without data behind it
        assert [t["table"] for t in d["other"]] == ["3.1", "3.1.1", "3.2", "5", "5.1", "6.1"]
        assert all(t["needs"] for t in d["other"])
        lines = {x["line"]: x for x in d["not_in_4a"]}
        assert lines["Held back"]["gst"] == money["held"]["gst"] and lines["On the portal, no bill"]["gst"] == "11160.00"
        assert "files nothing" in d["simulated"]


def test_the_17_5_line_points_to_the_bill_checks():
    with TestClient(dashboard.make_app()) as c:
        row = next(r for r in c.get("/api/gstr3b").json()["table4"] if r["code"] == "4(B)(1)")
        assert "section 17(5)" in row["source"] and "Bill checks flag" in row["source"]
