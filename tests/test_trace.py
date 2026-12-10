"""Trace this bill: each case's steps in order, from what is recorded, with "not yet" until a step happens."""

import pytest
from fastapi.testclient import TestClient

from gstagent import dashboard
from gstagent.mock_gstn.app import app as mock_app
from test_dashboard import TAMIL, W1, approve, decide, run_id


@pytest.fixture
def client():
    TestClient(mock_app).post("/mock-gstn/reset")
    yield TestClient(dashboard.make_app(lang="ta-IN"))
    TestClient(mock_app).post("/mock-gstn/reset")


def trace(c, cid):
    r = c.get(f"/api/cases/{cid}/trace")
    assert r.status_code == 200, r.text
    return {s["step"]: s for s in r.json()["steps"]}, [s["step"] for s in r.json()["steps"]]


def test_w1_from_the_portal_record_to_the_ca_decision(client):
    s, order = trace(client, W1)
    assert order == ["Bill photo", "Purchase register", "GSTR-2B", "Question", "Reply", "CA decision", "Return pack",
                     "Audit trail"]
    assert s["Purchase register"]["state"] == "no" and s["GSTR-2B"]["text"] == "CP/7781 dated 01-10-2026, GST ₹11,160"
    assert s["Question"]["state"] == s["Reply"]["state"] == s["CA decision"]["state"] == "not_yet"
    assert s["Return pack"]["text"] == "On the portal, no bill: CP/7781 (GST ₹11,160)"

    approve(client, W1)
    client.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": run_id(client)})
    approve(client, W1)
    assert decide(client, W1, "pending").status_code == 200
    s, _ = trace(client, W1)
    assert s["Question"]["text"].startswith("Approved by the owner, then: Sent to Manju") and s["Question"]["at"]
    assert s["Reply"]["text"] == f"Manju (receives goods at the shop) replied in Tamil: “{TAMIL}”, read as “never ordered”"
    assert s["CA decision"]["state"] == "done" and "Pending" in s["CA decision"]["text"]
    assert s["Audit trail"]["href"] == "#audit?case=W1%3A29CHCFC7955B1Z0%7CCP%2F7781"
    ats = [x["at"] for x in s.values() if x["at"]]
    assert ats == sorted(ats)  # the steps that happened read in time order


def test_w2_fixed_by_the_supplier_needs_no_ca_and_its_credit_comes_later(client):
    s, order = trace(client, "W2:B029")
    assert "Supplier's correction" in order and "Reply" not in order
    assert s["GSTR-2B"]["state"] == "no" and s["Purchase register"]["text"].startswith("BE/6074 dated")
    approve(client, "W2:B029")
    client.post("/api/cases/W2:B029/day", json={"run": run_id(client)})
    s, _ = trace(client, "W2:B029")
    # the fix shows on the portal check; the GSTR-2B file downloaded for the period still lacks it, and says so
    assert s["Supplier's correction"]["text"] == "check 1: matched" and s["GSTR-2B"]["state"] == "no"
    assert s["CA decision"]["state"] == "no" and s["CA decision"]["text"].startswith("Not needed: Supplier fixed it")
    assert s["Return pack"]["text"] == "Comes in a later month: BE/6074 (GST ₹4,320)"


def test_w3_lists_every_exposed_bill_and_the_cancellation(client):
    s, order = trace(client, "W3:29CHCFC7955B1Z0")
    assert "GST portal" in order and "Question" not in order
    assert s["Purchase register"]["text"].count("CP/") == 3
    assert s["Return pack"]["text"] == "Held back: registration cancelled: CP/9569, CP/5785, CP/8188 (GST ₹16,047)"


def test_an_unknown_case_is_404(client):
    assert client.get("/api/cases/W9:nope/trace").status_code == 404
