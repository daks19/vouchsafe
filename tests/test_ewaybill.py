"""Draft an e-way bill from a purchase bill: every field checked by a rule card; the number is SIMULATED."""

import json
from decimal import Decimal

from fastapi.testclient import TestClient

from gstagent import dashboard

TRIP = {"hsn": "8413", "vehicle_no": "tn 38 ab 1234", "from_pin": "641001", "to_pin": "570001", "distance_km": 430}


def test_a_bill_over_the_limit_gives_a_draft_that_passes_with_a_simulated_number_and_portal_json():
    with TestClient(dashboard.make_app()) as c:
        listed = c.get("/api/eway/bills").json()
        big = listed["bills"][0]
        assert big["needed"] == "yes" and Decimal(big["value"]) > 50000
        d = c.post("/api/eway/draft", json={**TRIP, "bill_id": big["bill_id"], "generate_on": f"{listed['today']}T10:30"}).json()
        assert d["ready"] and all(x["result"] == "pass" for x in d["checks"])
        assert {x["check"] for x in d["checks"]} == {"needed", "doc_age", "vehicle", "from_pin", "to_pin", "distance", "hsn"}
        assert d["validity"]["days"] == 3 and d["validity"]["valid_through_date"] == "2026-11-22"  # 430 km at 200 a day; day 1 ends the midnight after the 20th
        assert len(d["number"]) == 12 and d["number"].isdigit() and d["simulated"].startswith("SIMULATED")
        doc = json.loads(d["json"])
        bill = doc["billLists"][0]
        assert doc["_simulated"] and bill["vehicleNo"] == "TN38AB1234" and bill["docNo"] == big["invoice_no"]
        assert Decimal(str(bill["totInvValue"])) == Decimal(big["value"]) and bill["supplyType"] == "I"


def test_a_wrong_vehicle_number_or_pin_is_caught_and_no_number_is_given():
    with TestClient(dashboard.make_app()) as c:
        bill = c.get("/api/eway/bills").json()["bills"][0]["bill_id"]
        bad = {**TRIP, "bill_id": bill, "generate_on": "2026-11-19T10:30", "vehicle_no": "TN38AB123", "to_pin": "57001"}
        d = c.post("/api/eway/draft", json=bad).json()
        failed = {x["check"] for x in d["checks"] if x["result"] == "fail"}
        assert failed == {"vehicle", "to_pin"} and not d["ready"] and d["number"] is None and d["json"] is None
        assert c.post("/api/eway/draft", json={**bad, "bill_id": "NOPE"}).status_code == 404
