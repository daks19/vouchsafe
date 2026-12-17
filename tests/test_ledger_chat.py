from datetime import date

from fastapi.testclient import TestClient

from gstagent import dashboard
from gstagent.agent import demo
from gstagent.mock_gstn.app import app as mock_app


def client(**kw):
    TestClient(mock_app).post("/mock-gstn/reset")
    return TestClient(dashboard.make_app(**kw))


def entry(**overrides):
    return {"party": "Fictional customer", "gstin": "", "invoice_no": "DEMO-001", "invoice_date": "2026-10-12",
            "doc_type": "INV", "taxable": "1000", "rate": "18", "igst": "180", "cgst": "0", "sgst": "0", **overrides}


def test_sales_add_correct_void_totals_and_history():
    c = client()
    assert c.get("/api/ledger").json()["sales"] == []
    a = c.post("/api/ledger/sales", json=entry())
    assert a.status_code == 200, a.text
    r = a.json()
    assert r["total"] == "1180" and r["version"] == 1
    assert c.post("/api/ledger/sales", json=entry()).status_code == 409
    assert c.post("/api/ledger/sales", json=entry(invoice_no="DEMO-002", igst="20")).status_code == 422
    url = "/api/ledger/sales/" + r["id"]
    changed = c.put(url, json=entry(taxable="2000", igst="360", version=1))
    assert changed.status_code == 200 and changed.json()["version"] == 2
    assert c.put(url, json=entry(version=1)).status_code == 409
    assert c.get("/api/ledger").json()["sales_totals"]["total"] == "2360"
    assert c.post(url + "/void", json={"version": 1}).status_code == 409
    assert c.post(url + "/void", json={"version": 2}).status_code == 200
    view = c.get("/api/ledger").json()
    assert view["sales"] == [] and len(view["history"]) == 3
    assert view["history"][0]["entry"]["total"] == "1180"


def test_ledger_manual_purchase_uses_reconciliation_and_refuses_duplicate():
    c = client()
    before = c.get("/api/ledger").json()
    supplier = next(p for p in before["purchases"] if p["gstin"].startswith("29"))
    body = entry(party=supplier["party"], gstin=supplier["gstin"], invoice_no="MANUAL-NEW-001", igst="0", cgst="90", sgst="90")
    result = c.post("/api/ledger/purchases", json=body)
    assert result.status_code == 200, result.text
    r = result.json()
    assert r["source"] == "manual" and r["match"] == "missing_in_2b"
    assert any(p["id"] == r["id"] for p in c.get("/api/ledger").json()["purchases"])
    assert c.post("/api/ledger/purchases", json=body).status_code == 409
    assert any(r["id"] in x["case_id"] for x in c.get("/api/cases").json()["cases"])
    assert c.post("/api/ledger/purchases", json={**body,"invoice_no":"INVALID","igst":"180","cgst":"0","sgst":"0"}).status_code == 422


def test_ledger_refuses_assistant_writes_and_invalid_period():
    c = client()
    assert c.post("/api/ledger/sales", json=entry(), headers={dashboard.ROLE_HEADER:"assistant"}).status_code == 403
    assert c.post("/api/ledger/sales", json=entry(invoice_date="2026-09-12")).status_code == 422
    assert c.post("/api/ledger/sales", json=entry(taxable="NaN")).status_code == 422


def test_sales_credit_note_and_purchase_totals_are_separate():
    c = client()
    previous = c.get("/api/ledger").json()["purchase_totals"]
    assert c.post("/api/ledger/sales", json=entry()).status_code == 200
    assert c.post("/api/ledger/sales", json=entry(doc_type="CRN", invoice_no="CN-1", taxable="100", igst="18")).status_code == 200
    view = c.get("/api/ledger").json()
    assert view["purchase_totals"] == previous and view["sales_totals"]["total"] == "1062"


def test_phone_inbox_dedup_and_hash_bound_one_time_send():
    delivered = []
    c = client(phone_send=lambda person, text: delivered.append((person,text)) or "Telegram text")
    state = c.app.state
    message = {"type":"text","from":"123","id":"1","text":"Can you check my bill?"}
    assert state.phone_inbox("receiver","Shop receiver", message)
    assert state.phone_inbox("receiver","Shop receiver", message)
    assert len(c.get("/api/conversations").json()["inbox"]) == 1
    assert c.post("/api/conversations/draft", json={"person":"other","text":"hi"}).status_code == 404
    draft = c.post("/api/conversations/draft", json={"person":"receiver","text":"Please send the bill photo."}).json()
    assert delivered == []
    assert c.post("/api/conversations/send", json={"token":draft["token"]}, headers={dashboard.USER_HEADER:"another"}).status_code == 409
    assert c.post("/api/conversations/send", json={"token":draft["token"],"text":"changed"}).status_code == 200
    assert delivered == [("receiver","Please send the bill photo.")]
    assert c.post("/api/conversations/send", json={"token":draft["token"]}).status_code == 409
    assert c.get("/api/conversations").json()["inbox"][0]["direction"] == "sent"


def test_sales_and_inbox_survive_workspace_restart(tmp_path):
    db = str(tmp_path / "ledger.db")
    a = dashboard.make_app(mode="real", db=db)
    c = TestClient(a)
    assert c.post("/api/ledger/sales", json=entry()).status_code == 200
    a.state.phone_inbox("owner","Owner", {"type":"text","from":"1","id":"4","text":"Question"})
    b = TestClient(dashboard.make_app(mode="real", db=db))
    assert b.get("/api/ledger").json()["sales"][0]["invoice_no"] == "DEMO-001"
    assert b.get("/api/conversations").json()["inbox"][0]["text"] == "Question"


def test_manual_purchase_void_preserves_history_and_excludes_from_register():
    c = client()
    supplier = next(p for p in c.get("/api/ledger").json()["purchases"] if p["gstin"].startswith("29"))
    body = entry(party=supplier["party"], gstin=supplier["gstin"], invoice_no="MANUAL-VOID-001", igst="0", cgst="90", sgst="90")
    r = c.post("/api/ledger/purchases", json=body).json()
    bid = r["id"]
    assert c.post(f"/api/ledger/purchases/{bid}/void").status_code == 200
    view = c.get("/api/ledger").json()
    assert not any(p["id"] == bid for p in view["purchases"])
    assert view["history"][-1]["action"] == "manual purchase voided"
    assert c.post("/api/ledger/purchases", json=body).status_code == 200


def test_voided_purchase_is_excluded_from_return_totals_and_readback():
    c = client()
    before = c.get("/api/money").json()
    supplier = next(p for p in c.get("/api/ledger").json()["purchases"] if p["gstin"].startswith("29"))
    invoice_no = "MANUAL-VOID-RETURN"
    body = entry(party=supplier["party"], gstin=supplier["gstin"], invoice_no=invoice_no,
                 igst="0", cgst="90", sgst="90")
    added = c.post("/api/ledger/purchases", json=body)
    assert added.status_code == 200
    bid = added.json()["id"]
    assert c.post(f"/api/ledger/purchases/{bid}/void").status_code == 200

    money = c.get("/api/money")
    assert money.status_code == 200 and money.json() == before
    assert c.get("/api/reconcile").status_code == 200
    readback = c.get("/api/readback")
    assert readback.status_code == 200 and invoice_no not in readback.json()["text"]
    assert "voided by the CA" in c.get(f"/api/cases/W2:{bid}").json()["outcome"]


def test_demo_inbox_message_is_explicitly_simulated():
    c = client()
    assert c.post("/api/conversations/demo-message", json={"person":"receiver","text":"Please check the bill."}).status_code == 200
    assert c.get("/api/conversations").json()["inbox"][0]["source"] == "simulated phone text"
    draft = c.post("/api/conversations/draft", json={"person":"receiver","text":"I will review."}).json()
    assert c.post("/api/conversations/send", json={"token":draft["token"]}).json()["source"] == "simulated channel"
