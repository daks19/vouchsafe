"""The data pages' backend: figures from the files and rule cards; IMS needs a reason and a push."""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from gstagent import audit_api, dashboard, suppliers_api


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
        # the TDS page: a contractor's bill that takes the year past ₹1 lakh is taxed on the whole year
        tds = c.post("/api/rules/tds.contractor", json={"inputs": {"payee_holder_type": "individual", "bill_base": "20000",
                                                                    "aggregate_before": "100000", "payee_has_pan": True}})
        assert str(tds.json()["value"]["tds"]) == "1200" and tds.json()["value"]["payment_code"] == "1023"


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
        assert m["lang"].endswith("-IN") and m["language"]  # the code sets the text's script; the name is for people


def test_conversations_show_a_suppliers_reply():
    app = dashboard.make_app()
    with TestClient(app) as c:
        cid = next(x["case_id"] for x in c.get("/api/cases").json()["cases"] if x["case_id"].startswith("W2:"))
        app.state.note(cid, "supplier.replied", "Bharath Electricals wrote: filed in GSTR-1A today")
        m = c.get("/api/conversations").json()["messages"][0]
        assert (m["case_id"], m["direction"], m["text"]) == (cid, "reply", "Bharath Electricals wrote: filed in GSTR-1A today")
        assert m["person"]  # the supplier, from the case


def test_return_pack_counts_the_same_bills_as_the_read_back():
    with TestClient(dashboard.make_app()) as c:
        itc = {x["kind"]: x for x in c.get("/api/reconcile").json()["itc"]}
        text = c.get("/api/readback").json()["text_en"] or c.get("/api/readback").json()["text"]
        ready = itc["ready"]
        assert f"{ready['bills']} bills match" in text  # the cancelled supplier's bills are held in both
        assert sum(Decimal(ready[h]) for h in ("igst", "cgst", "sgst")) == Decimal("161820.50")
        assert all(len(x["list"]) == x["bills"] for x in itc.values())
        assert any(b["case_id"].startswith("W3:") for b in itc["cancelled"]["list"])  # each held bill opens its case


def test_return_pack_shows_book_and_gstr2b_gst_and_what_is_held():
    with TestClient(dashboard.make_app()) as c:
        itc = c.get("/api/reconcile").json()["itc"]
        assert [x["kind"] for x in itc] == ["ready", "as_filed", "not_reported", "amount_differs", "cancelled",
                                           "duplicates", "portal_only"]
        k = {x["kind"]: x for x in itc}
        tsw = k["amount_differs"]["list"][0]
        assert (tsw["invoice_no"], tsw["book_gst"], tsw["gstr2b_gst"], tsw["held"]) == ("TSW/1489", "9720.00", "8100.00", "1620.00")
        assert (k["as_filed"]["gstr2b_gst"], k["as_filed"]["held"]) == ("8100.00", None)
        assert (k["duplicates"]["list"][0]["invoice_no"], k["duplicates"]["held"]) == ("SGT/1088", None)
        assert (k["portal_only"]["list"][0]["invoice_no"], k["portal_only"]["book_gst"]) == ("CP/7781", None)
        assert sum(Decimal(k[x]["held"]) for x in ("not_reported", "amount_differs", "cancelled")) == Decimal("27477.00")


def test_bill_inbox_lists_each_photo_with_its_outcome():
    with TestClient(dashboard.make_app()) as c:
        first = c.get("/api/bills").json()
        assert first["bills"] == [] and len(first["samples"]) == 4
        for s in first["samples"]:
            photo = c.get(f"/api/bills/samples/{s['name']}")
            assert c.post("/api/bills", content=photo.content, headers={"content-type": "image/png"}).status_code == 200
        bills = c.get("/api/bills").json()["bills"]
        assert len(bills) == 4 and all(b["outcome"] for b in bills)
        assert bills[0]["outcome"].startswith("Needs a clearer photo")  # a photo that failed its checks still shows
        assert any(b["case_id"] == f"W2:{b['bill_id']}" for b in bills)  # the bill the supplier hasn't reported
        assert c.get("/api/bills/samples/..%2Fpyproject").status_code == 404


def test_a_failed_photo_keeps_its_file_name_and_the_check_that_failed():
    with TestClient(dashboard.make_app()) as c:
        photo = c.get("/api/bills/samples/kaveri_wrong_split").content
        c.post("/api/bills", content=photo, headers={"content-type": "image/png", "x-filename": "IMG%2020261019.png"})
        row = c.get("/api/bills").json()["bills"][0]
        assert row["filename"] == "IMG 20261019.png" and row["bill_id"] is None
        assert row["outcome"].startswith("Needs a clearer photo: Supplier and place of supply are both in state 29")


def test_a_bill_opens_for_review_with_its_photo_fields_gstin_and_match():
    with TestClient(dashboard.make_app()) as c:
        for s in c.get("/api/bills").json()["samples"]:
            sent = c.get(f"/api/bills/samples/{s['name']}").content
            c.post("/api/bills", content=sent, headers={"content-type": "image/png"})
        bills = c.get("/api/bills").json()["bills"]
        assert all(b["photo_id"] for b in bills)
        w2 = next(b for b in bills if b["case_id"] == f"W2:{b['bill_id']}")
        r = c.get(f"/api/bills/{w2['photo_id']}").json()
        assert r["read"] and r["case_id"] == w2["case_id"] and r["outcome"] == w2["outcome"]
        assert r["gstin"]["valid"] and r["match"]["status"] == "missing_in_2b" and r["gstr2b"] is None
        assert [f["key"] for f in r["fields"]][:2] == ["supplier_name", "supplier_gstin"]
        photo = c.get(f"/api/bills/{w2['photo_id']}/photo")
        assert photo.headers["content-type"] == "image/png" and photo.content[:4] == b"\x89PNG"
        bad = c.get(f"/api/bills/{bills[0]['photo_id']}").json()  # the photo that needs a re-snap
        assert not bad["read"] and bad["outcome"].startswith("Needs a clearer photo")
        assert bad["checks"][0]["reason"] and all("unclear" in f for f in bad["fields"])
        assert c.get("/api/bills/IMG999").status_code == 404 and c.get("/api/bills/..%2Fx/photo").status_code == 404


def test_impact_counts_from_the_cases_and_says_how():
    c = TestClient(dashboard.make_app())
    got = c.get("/api/impact").json()
    assert not got["real"] and "fictional" in got["source"]
    rows = {r["label"]: r for r in got["rows"]}
    assert rows["Ready to claim"]["value"] == "₹1,61,820.50 on 30 bills"  # same as the read-back
    assert rows["GST at stake on open cases"]["value"] == f"{c.get('/api/cases').json()['at_stake']} on 6 cases"
    assert "₹27,477 on 7 bills" in rows["GST at stake on open cases"]["method"]
    assert rows["Bills checked against GSTR-2B"]["n"] == 39 and rows["Follow-ups opened"]["value"] == f"{got['cases']} cases"
    assert all(r["method"] and isinstance(r["n"], int) for r in got["rows"])


def test_reconcile_summary_adds_up_per_status():
    got = TestClient(dashboard.make_app()).get("/api/reconcile").json()
    lines = {l["status"]: l for l in got["summary"]}
    assert lines["total"]["books"]["count"] == 39 and lines["total"]["gstr2b"]["count"] == 37
    assert lines["amount_mismatch"]["diff"]["tax"] == "1620.00"            # books ₹9,720 vs 2B ₹8,100
    assert lines["missing_in_books"]["diff"]["count"] == -2                 # on the portal, not in the books
    assert sum(l["books"]["count"] for s, l in lines.items() if s != "total") == 39


def test_a_supplier_page_has_their_bills_cases_at_stake_and_every_message():
    with TestClient(dashboard.make_app()) as c:
        top = c.get("/api/suppliers").json()["suppliers"][0]
        p = c.get(f"/api/suppliers/{top['supplier']}").json()
        assert len(p["bills"]) == top["bills"] and p["in_books"] >= p["in_books_and_2b"]
        assert sum(Decimal(x["stake"]) for x in p["open_cases"]) == Decimal(p["open_stake"]) > 0
        assert all(b["case_id"] in {x["case_id"] for x in p["open_cases"]} for b in p["bills"] if b["case_id"])
        assert p["messages"] == []
        first = p["open_cases"][0]["case_id"]
        w = c.get(f"/api/cases/{first}").json()["waiting"]
        c.post(f"/api/cases/{first}/approve", json={"approve": True, "sha256": w["sha256"]})
        sent = c.get(f"/api/suppliers/{top['supplier']}").json()["messages"]
        assert sent and {m["case_id"] for m in sent} == {first} and sent[0]["direction"] == "sent"
        assert c.get("/api/suppliers/Nobody%20Traders").status_code == 404


def test_settings_show_the_business_people_languages_and_ai(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    monkeypatch.delenv("PAID_LLM", raising=False)
    got = TestClient(dashboard.make_app(lang="hi-IN")).get("/api/settings").json()
    assert got["business"]["gstin"] == "29KEMPR1791C1ZW" and got["business"]["period"] == "102026"
    assert len({p["language"] for p in got["people"]}) > 1  # each person in their own language, not one
    assert got["ai"] == {"live": False, "provider": "claude", "model": None, "paid": False}
    monkeypatch.setenv("PAID_LLM", "yes")
    assert TestClient(dashboard.make_app()).get("/api/settings").json()["ai"]["paid"]


def test_settings_say_the_live_ai_is_on_when_the_public_demo_uses_it(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert TestClient(dashboard.make_app(live_ai=True)).get("/api/settings").json()["ai"]["live"] is True


def test_the_demo_keeps_only_the_latest_bill_photos(monkeypatch):
    monkeypatch.setattr(dashboard, "DEMO_PHOTOS", 1)
    with TestClient(dashboard.make_app()) as c:
        for s in c.get("/api/bills").json()["samples"][:2]:
            c.post("/api/bills", content=c.get(f"/api/bills/samples/{s['name']}").content, headers={"content-type": "image/png"})
        first, last = [b["photo_id"] for b in c.get("/api/bills").json()["bills"]][::-1]
        assert c.get(f"/api/bills/{first}/photo").status_code == 404 and not c.get(f"/api/bills/{first}").json()["photo"]
        assert c.get(f"/api/bills/{last}/photo").status_code == 200 and c.get(f"/api/bills/{last}").json()["photo"]


def test_a_cancelled_suppliers_case_shows_on_their_page():
    with TestClient(dashboard.make_app()) as c:
        p = c.get("/api/suppliers/Chamundi Packaging").json()
        w3 = next(x for x in p["open_cases"] if x["workflow"] == "W3")
        assert w3["case_id"] == "W3:29CHCFC7955B1Z0" and w3["stake_label"] == "GST on exposed bills"


def test_supplier_page_lists_problem_bills_side_by_side_and_the_latest_contact():
    from urllib.parse import quote
    with TestClient(dashboard.make_app()) as c:
        got = c.get(f"/api/suppliers/{quote('Tumkur Steel Works')}").json()
        assert got["problems"] == [{"invoice_no": "TSW/1489", "status": "amount_mismatch", "case_id": "W2:B032",
                                    "book_gst": "9720.00", "gstr2b_gst": "8100.00", "held": "1620.00", "age_days": 24, "age": "0-30"}]
        assert got["latest"] is None  # nothing sent yet
        ok = c.get(f"/api/suppliers/{quote('Sri Ganesh Traders')}").json()
        assert ok["problems"] == [] and ok["latest"] is None


def test_deadline_rows_name_their_rule_card_and_client():
    got = TestClient(dashboard.make_app()).get("/api/deadlines").json()
    assert got["client"] and all(r["rule"] == "gst.filing_calendar@1" for r in got["rows"])


def test_credit_at_risk_by_age_adds_up_and_each_bucket_lists_its_bills():
    with TestClient(dashboard.make_app()) as c:
        for v in c.get("/api/suppliers").json()["suppliers"]:
            ages = v["by_age"]
            assert list(ages) == ["0-30", "31-60", "61+"]
            assert sum(Decimal(b["gst"]) for b in ages.values()) == Decimal(v["at_risk"]), v["supplier"]
            page = c.get(f"/api/suppliers/{v['supplier']}").json()
            for k, b in ages.items():  # the bucket opens exactly the problem bills of that age
                assert sorted(b["bills"]) == sorted(p["invoice_no"] for p in page["problems"]
                                                    if p["age"] == k and Decimal(p["held"])), (v["supplier"], k)
        # 19 Nov: a bill dated 27 Oct is 23 days old
        ul = c.get("/api/suppliers/Udupi Logistics").json()["problems"][0]
        assert (ul["invoice_no"], ul["age_days"], ul["age"]) == ("UL/131", 23, "0-30")


def test_each_reconciled_invoice_carries_its_signed_difference():
    rows = TestClient(dashboard.make_app()).get("/api/reconcile").json()["rows"]
    for r in rows:
        want = Decimal((r["books"] or {}).get("tax", "0")) - Decimal((r["gstr2b"] or {}).get("tax", "0"))
        assert Decimal(r["diff"]["tax"]) == want, r["supplier"]
    assert [r["diff"]["tax"] for r in rows if r["status"] == "amount_mismatch"] == ["1620.00"]


def test_vendor_chase_totals_add_up_from_the_suppliers():
    with TestClient(dashboard.make_app()) as c:
        got = c.get("/api/suppliers").json()
        vs, t = got["suppliers"], got["totals"]
        assert Decimal(t["at_risk"]) == sum(Decimal(v["at_risk"]) for v in vs) > 0
        assert {k: Decimal(g) for k, g in t["by_age"].items()} == {
            k: sum(Decimal(v["by_age"][k]["gst"]) for v in vs) for k in ("0-30", "31-60", "61+")}
        assert t["with_problems"] == sum(1 for v in vs if v["problems"]) and t["suppliers"] == len(vs)


def test_each_return_pack_line_carries_the_figure_the_money_page_counts():
    with TestClient(dashboard.make_app()) as c:
        k = {x["kind"]: x for x in c.get("/api/reconcile").json()["itc"]}
        m = c.get("/api/money").json()
        assert k["ready"]["gst"] == m["ready"]["gst"]
        assert k["as_filed"]["gst"] == m["as_filed"]["gst"]
        held = sum(Decimal(k[x]["gst"]) for x in ("not_reported", "amount_differs", "cancelled"))
        assert held == Decimal(m["held"]["gst"])
        assert k["portal_only"]["gst"] == m["portal_only"]["gst"]
        assert k["duplicates"]["gst"] == k["duplicates"]["book_gst"]


def test_vendor_chase_knows_the_last_message_and_the_last_reply():
    rows = [{"supplier": "Udupi Logistics", "books": {"invoice_no": "UL/1", "date": "2026-11-01"}, "gstr2b": None,
             "at_risk": "10.00", "status": "missing_in_2b"}]
    tl = [{"at": "2026-11-20T05:00:00+00:00", "kind": "supplier.messaged", "summary": "sent"},
          {"at": "2026-11-21T05:00:00+00:00", "kind": "supplier.replied", "summary": "filed"}]
    v = suppliers_api.vendors(rows, {"W2:1": "Udupi Logistics"}, {"W2:1": {"workflow": "W2"}}, {"W2:1": {"timeline": tl}},
                              date(2026, 11, 26))
    assert [e["kind"] for e in v[0]["history"]] == ["supplier.messaged", "supplier.replied"]
