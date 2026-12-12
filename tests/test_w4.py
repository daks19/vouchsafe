"""W4: a supplier's credit note. The owner says what it was for; the rule card and the CA decide; the CA's click
is the IMS action, with the input credit to reduce per tax head. Offline: scripted reply reading, mock portal."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from gstagent import dashboard, data
from gstagent.mock_gstn.app import app as mock_app

HF = "W4:29DRWFH2028S1ZC|HF/CN/07"   # in the purchase register; ₹75 CGST + ₹75 SGST
NH = "W4:29SMBPN4622B1ZW|NH/CN/12"   # not in the register; ₹360 CGST + ₹360 SGST


@pytest.fixture
def c():
    TestClient(mock_app).post("/mock-gstn/reset")
    yield TestClient(dashboard.make_app(lang="hi-IN"))
    TestClient(mock_app).post("/mock-gstn/reset")


def case(c, cid):
    return c.get(f"/api/cases/{cid}").json()


def approve(c, cid):
    r = c.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": case(c, cid)["waiting"]["sha256"]})
    assert r.status_code == 200, r.text


def to_ca(c, cid, said):
    approve(c, cid)  # the question to the owner
    run = c.get("/api/cases").json()["run"]
    assert c.post(f"/api/cases/{cid}/reply", json={"text": said, "run": run}).status_code == 200
    w = case(c, cid)["waiting"]
    assert w["action"] == "ca_handoff"
    approve(c, cid)
    return case(c, cid)["waiting"]


def decide(c, cid, choice, reason="", amounts=None):
    w = case(c, cid)["waiting"]
    return c.post(f"/api/cases/{cid}/decide", json={"choice": choice, "reason": reason, "sha256": w["sha256"],
                                                     "amounts": amounts or {}})


def ims(cid):
    key = cid.split(":", 1)[1]
    recs = TestClient(mock_app).get("/mock-gstn/ims", params={"gstin": data.load_profile().gstin,
                                                              "rtnprd": "102026"}).json()["records"]
    return next(r for r in recs if r["key"] == key)


def test_credit_note_opens_w4_not_w1(c):
    ids = [x["case_id"] for x in c.get("/api/cases").json()["cases"]]
    assert NH in ids and HF in ids and not any(i.startswith("W1:") and "NH/CN" in i for i in ids)


def test_in_register_still_asks_the_reason(c):
    w = case(c, HF)["waiting"]
    assert w["type"] == "approval" and w["action"] == "message"
    assert "goods you sent back, a discount" in (w.get("text_en") or w["text"])


def test_w4_question_goes_in_owner_language(c):
    w = case(c, NH)["waiting"]
    assert w["lang"] == "hi-IN" or "Shown in English" in (w.get("note") or "")
    approve(c, NH)
    assert case(c, NH)["outbox"][0]["voice"] is True


def test_returned_recommends_full_reduction(c):
    text = to_ca(c, HF, "Sent goods back")["text"]
    assert "reduce input credit by ₹150" in text and "Check before deciding: credit taken on the original bill" in text


def test_discount_before_nov_2026_needs_ca_check(c):
    text = to_ca(c, NH, "Discount")["text"]
    assert "agreed before the sale" in text and "From 1 Nov 2026 this check is no longer needed" in text


def test_not_known_recommends_pending_with_deadline(c):
    w = to_ca(c, NH, "Don't know")
    assert "Keep it Pending" in w["text"] and "counts as accepted" in w["text"]
    assert {"accept_full", "accept_part", "accept_none", "pending", "reject"} <= set(w["options"])
    assert "accept" not in w["options"] and w["heads"] == {"igst": "0", "cgst": "360.00", "sgst": "360.00"}


def test_unclear_twice_goes_to_the_ca(c):
    approve(c, NH)
    run = c.get("/api/cases").json()["run"]
    c.post(f"/api/cases/{NH}/reply", json={"text": "Let me check", "run": run})
    approve(c, NH)  # asked again
    c.post(f"/api/cases/{NH}/reply", json={"text": "hmm", "run": run})
    assert case(c, NH)["waiting"]["action"] == "ca_handoff"


def test_accept_full_sends_itc_reduce(c):
    to_ca(c, NH, "Sent goods back")
    assert decide(c, NH, "accept_full").status_code == 200
    r = ims(NH)
    assert r["action"] == "ACCEPTED" and r["itc_reduce"] == {"igst": "0", "cgst": "360.00", "sgst": "360.00"}
    v = case(c, NH)
    assert v["outcome"].startswith("The CA accepted it in IMS, reducing input credit by ₹720")
    row = next(r for r in c.get("/api/ims-list").json()["rows"] if r["case_id"] == NH)
    assert row["action"] == "Accepted", row  # read from "NH/CN/12 ACCEPTED, reducing …"


def test_accept_part_sends_typed_amounts_and_moves_the_claim(c):
    before = Decimal(c.get("/api/money").json()["ready"]["gst"])
    to_ca(c, NH, "Discount")
    r = decide(c, NH, "accept_part", "Only part of the discount carried GST", {"cgst": "100", "sgst": "100.50"})
    assert r.status_code == 200, r.text
    assert ims(NH)["itc_reduce"] == {"igst": "0", "cgst": "100", "sgst": "100.50"}
    assert Decimal(c.get("/api/money").json()["ready"]["gst"]) == before - Decimal("200.50")
    rb = c.get("/api/readback").json()
    en = rb["text_en"] or rb["text"]  # no recording for this new text: shown in English
    assert "NH/CN/12: GST ₹200.50" in en and "is ₹1,61,620." in en  # the net, the same as the Return pack


def test_accept_none_needs_a_reason(c):
    to_ca(c, NH, "Discount")
    assert decide(c, NH, "accept_none").status_code == 422
    assert decide(c, NH, "accept_none", "Commercial credit note, no GST").status_code == 200
    assert ims(NH)["itc_reduce"] == {"igst": "0", "cgst": "0", "sgst": "0"}


def test_w4_amounts_are_checked(c):
    to_ca(c, NH, "Discount")
    for bad in ({"cgst": "-1"}, {"cgst": "999"}, {"cgst": "abc"}, {"cgst": "1.234"}, {"igst": "1"}):
        r = decide(c, NH, "accept_part", "typed", bad)
        assert r.status_code == 422, (bad, r.text)
    assert decide(c, NH, "accept_part", "", {"cgst": "1"}).status_code == 422  # a reason is needed too
    assert ims(NH)["action"] == "NO_ACTION" and ims(NH)["itc_reduce"] is None


def test_pending_says_until_when(c):
    to_ca(c, NH, "Don't know")
    assert decide(c, NH, "pending", "Asking the supplier").status_code == 200
    assert ims(NH)["action"] == "PENDING"
    assert case(c, NH)["outcome"].startswith("The CA kept it Pending in IMS until ")


def test_ims_board_locks_w4_rows(c):
    rows = {r["key"]: r for r in c.get("/api/ims").json()["rows"]}
    row = rows[NH.split(":", 1)[1]]
    assert row["locked"] and row["case_id"] == NH
    r = c.post("/api/ims", json={"key": row["key"], "action": "ACCEPTED", "reason": ""})
    assert r.status_code == 409


def test_waiting_credit_notes_leave_the_claim_and_are_listed(c):
    m = c.get("/api/money").json()
    assert Decimal(m["credit_notes"]["waiting"]["gst"]) == Decimal("870.00")  # ₹150 + ₹720
    assert m["credit_notes"]["reduced"]["bills"] == 0


def test_w4_off_for_real_clients_by_default(monkeypatch):
    monkeypatch.delenv("W4_REAL", raising=False)
    assert "W4" not in data.real_workflows()
    monkeypatch.setenv("W4_REAL", "1")
    assert "W4" in data.real_workflows()


def test_w4_has_no_close_and_a_declined_case_frees_the_board(c):
    before = Decimal(c.get("/api/money").json()["ready"]["gst"])
    w = case(c, NH)["waiting"]
    assert c.post(f"/api/cases/{NH}/approve", json={"approve": False, "sha256": w["sha256"]}).status_code == 200
    assert Decimal(c.get("/api/money").json()["ready"]["gst"]) == before - Decimal("720")  # deemed accepted in 2B
    row = next(r for r in c.get("/api/ims").json()["rows"] if r["key"] == NH.split(":", 1)[1])
    assert not row.get("locked")
    assert "closed" not in to_ca(c, HF, "Discount")["options"]


def test_w4_question_goes_to_the_owner_in_real_mode():
    from gstagent.workspaces import person_of
    assert person_of(NH, "Owner (Sri Lakshmi Agro Traders)", "29SMBPN4622B1ZW") == "owner"


def test_w1_dont_know_is_still_asked_again():  # the W4 answers don't leak into W1
    from gstagent.agent.demo import offline_classify
    from gstagent.agent import graph
    assert offline_classify("Did it arrive?", "I don't know") in graph.W4_REASONS  # the reader's label
    assert graph.w1_label(offline_classify("Did it arrive?", "I don't know")) == "unclear"
