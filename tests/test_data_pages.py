"""The data pages' backend: figures from the files and rule cards; IMS needs a reason and a push."""

from fastapi.testclient import TestClient

from gstagent import audit_api, dashboard


def test_reconcile_suppliers_deadlines_rules():
    with TestClient(dashboard.make_app()) as c:
        rows = c.get("/api/reconcile").json()["rows"]
        assert {"matched", "missing_in_2b", "missing_in_books"} <= {r["status"] for r in rows}
        assert any(r["case_id"] for r in rows)
        top = c.get("/api/suppliers").json()["suppliers"][0]
        assert float(top["at_risk"]) > 0
        due = c.get("/api/deadlines").json()["rows"]
        assert due == sorted(due, key=lambda r: r["due"]) and due
        assert c.get("/api/deadlines.ics").text.startswith("BEGIN:VCALENDAR")
        assert "gst.late_fee" in {r["id"] for r in c.get("/api/rules").json()["rules"]}
        fee = c.post("/api/rules/gst.late_fee", json={"inputs": {"days_late": "10", "nil_return": False,
                     "turnover": "9000000", "cash_tax": "10000"}}).json()
        assert fee["value"] == {"late_fee": "500", "interest": "49.32"}
        assert c.post("/api/rules/gst.late_fee", json={"inputs": {}}).status_code == 422
        assert c.post("/api/rules/no.such", json={}).status_code == 404


def test_ims_needs_a_reason_and_only_push_changes_the_portal():
    with TestClient(dashboard.make_app()) as c:
        row = c.get("/api/ims").json()["rows"][0]
        assert c.post("/api/ims", json={"key": row["key"], "action": "REJECTED"}).status_code == 422
        queued = c.post("/api/ims", json={"key": row["key"], "action": "PENDING", "reason": "goods not seen"}).json()
        first = next(r for r in queued["rows"] if r["key"] == row["key"])
        assert first["queue"] == "ready" and first["action"] == row["action"]
        pushed = c.post("/api/ims/push").json()
        first = next(r for r in pushed["rows"] if r["key"] == row["key"])
        assert first["queue"] == "pushed" and first["action"] == "PENDING"


def test_audit_chain_notices_an_edit_and_conversations_record_sends():
    with TestClient(dashboard.make_app()) as c:
        a = c.get("/api/audit").json()
        assert audit_api.verify(a["events"], a["fingerprint"])["ok"]
        a["events"][0]["summary"] = "edited"
        assert c.post("/api/audit/verify", json=a).json() == {"ok": False, "first_bad": 0}
        assert c.get("/api/conversations").json()["messages"] == []  # nothing is sent before an approval
        cid = next(k for k in (x["case_id"] for x in c.get("/api/cases").json()["cases"]) if k.startswith("W1:"))
        w = c.get(f"/api/cases/{cid}").json()["waiting"]
        c.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": w["sha256"]})
        m = c.get("/api/conversations").json()["messages"][0]
        assert (m["person"], m["text"], m["direction"]) == (w["to"], w["text"], "sent")  # the message, to whom it went


def test_conversations_show_a_suppliers_reply():
    app = dashboard.make_app()
    with TestClient(app) as c:
        cid = next(x["case_id"] for x in c.get("/api/cases").json()["cases"] if x["case_id"].startswith("W2:"))
        app.state.note(cid, "supplier.replied", "Bharath Electricals wrote: filed in GSTR-1A today")
        m = c.get("/api/conversations").json()["messages"][0]
        assert (m["case_id"], m["direction"], m["text"]) == (cid, "reply", "Bharath Electricals wrote: filed in GSTR-1A today")
        assert m["person"]  # the supplier, from the case
