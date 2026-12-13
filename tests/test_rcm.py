"""Rent to an unregistered landlord: reverse charge in cash, a self-invoice draft, and who is outside it."""

from fastapi.testclient import TestClient

from gstagent import dashboard

BODY = {"landlord": "R. Prakash", "address": "2nd Cross, Saraswathipuram, Mysuru", "rent": "25000", "paid_on": "2026-10-22",
        "received_on": "2026-10-05", "supplier_state": "29", "property_state": "29",
        "landlord_registered": False, "ordinary_rent": True}


def client() -> TestClient:
    return TestClient(dashboard.make_app())


def test_rent_from_an_unregistered_landlord_gives_the_tax_and_a_self_invoice():
    with client() as c:
        got = c.post("/api/rcm/rent", json=BODY).json()
        assert got["result"]["value"]["applies"] is True and got["result"]["value"]["tax"] == "4500.00"
        inv = got["self_invoice"]
        assert inv["issue_by"] == "2026-11-04" and inv["sac"] == "997212" and inv["reverse_charge"] == "Yes"
        assert inv["buyer"]["gstin"] == "29KEMPR1791C1ZW" and inv["supplier"]["gstin"] == "Not registered"


def test_a_landlord_with_a_gstin_has_no_self_invoice():
    with client() as c:
        got = c.post("/api/rcm/rent", json={**BODY, "landlord_registered": True}).json()
        assert got["self_invoice"] is None and got["result"]["value"]["applies"] is False


def test_bad_amounts_and_long_names_are_refused():
    with client() as c:
        assert c.post("/api/rcm/rent", json={**BODY, "rent": "0"}).status_code == 422
        assert c.post("/api/rcm/rent", json={**BODY, "rent": "100000001"}).status_code == 422
        assert c.post("/api/rcm/rent", json={**BODY, "landlord": "x" * 121}).status_code == 422


def test_the_gstr3b_draft_points_to_the_rent_calculator():
    with client() as c:
        d = c.get("/api/gstr3b").json()
        row = next(r for r in d["table4"] if r["code"] == "4(A)(3)")
        assert "Rent paid to an unregistered landlord" in row["source"]
        assert "unregistered landlord" in next(t for t in d["other"] if t["table"] == "3.1")["needs"]


def test_tax_head_uses_supplier_location_and_property_not_recipient():
    with client() as c:
        for supplier, prop, igst in [("33", "33", "0.00"), ("33", "29", "4500.00")]:
            v = c.post("/api/rcm/rent", json={**BODY, "supplier_state": supplier, "property_state": prop}).json()
            assert v["self_invoice"]["igst"] == igst
            assert v["result"]["value"]["itc_eligible"] is None


def test_unconfirmed_location_and_legacy_payment_only_inputs_cannot_generate_a_draft():
    with client() as c:
        for change in [{"supplier_state": ""}, {"property_state": "99"}, {"ordinary_rent": False},
                       {"landlord_registered": None}, {"received_on": "2024-10-20"}]:
            got = c.post("/api/rcm/rent", json={**BODY, **change}).json()
            assert got["result"]["value"]["applies"] is None and got["self_invoice"] is None
        legacy = {k: v for k, v in BODY.items() if k != "received_on"}
        assert c.post("/api/rcm/rent", json=legacy).status_code == 422
