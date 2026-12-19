"""CA dashboard API over the live agent. Offline: simulated channel, scripted reply reading, no translation."""

from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient

from gstagent import assistant, dashboard, llm
from gstagent.agent import demo
from gstagent.channels import live, voice
from gstagent.mock_gstn.app import app as mock_app

W1 = "W1:29CHCFC7955B1Z0|CP/7781"
TAMIL = demo.REPLIES["ta-IN"]


@pytest.fixture
def client():
    TestClient(mock_app).post("/mock-gstn/reset")
    yield TestClient(dashboard.make_app(lang="ta-IN"))
    TestClient(mock_app).post("/mock-gstn/reset")


def test_tally_attachment_matches_the_summary(client):
    from xml.etree import ElementTree

    response = client.get("/api/tally.xml")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/xml"
    assert response.headers["content-disposition"] == 'attachment; filename="vouchsafe-102026-purchases.xml"'
    summary = client.get("/api/tally").json()
    assert len(ElementTree.fromstring(response.content).findall(".//VOUCHER")) == summary["vouchers"] > 0


def run_id(c):  # which run of the scenario the page loaded; Reset starts a new one
    return c.get("/api/cases").json()["run"]


def case(c, cid):
    return c.get(f"/api/cases/{cid}").json()


def approve(c, cid, yes=True):
    return c.post(f"/api/cases/{cid}/approve", json={"approve": yes, "sha256": case(c, cid)["waiting"]["sha256"]})


def decide(c, cid, choice, reason=""):
    w = case(c, cid)["waiting"]
    return c.post(f"/api/cases/{cid}/decide", json={"choice": choice, "note": "", "reason": reason,
                                                     "not_applicable": [], "sha256": w["sha256"]})


def to_ca(c):
    approve(c, W1)
    c.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": run_id(c)})
    approve(c, W1)
    return case(c, W1)["waiting"]


def statuses(c):
    return {x["case_id"]: x["status"] for x in c.get("/api/cases").json()["cases"]}


def test_lists_every_case_with_status_and_readiness(client):
    r = client.get("/api/cases")
    body = r.json()
    assert r.headers["X-Simulated"] == "true" and len(body["cases"]) == 8
    assert body["readiness"] == {"resolved": 0, "total": 8}
    assert set(statuses(client).values()) == {"waiting_approval"}
    assert body["channel"] == "none" and body["lang"] == "ta-IN" and body["last_error"] is None
    assert next(x for x in body["cases"] if x["case_id"] == W1)["title"] == "Chamundi Packaging CP/7781"


def test_stage_path_from_question_to_ca_decision(client):
    assert approve(client, W1).status_code == 200
    assert statuses(client)[W1] == "waiting_reply"
    assert client.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": run_id(client)}).status_code == 200
    assert approve(client, W1).status_code == 200
    w = case(client, W1)["waiting"]
    assert w["type"] == "ca_decision" and statuses(client)[W1] == "waiting_ca"
    r = decide(client, W1, "pending")
    assert r.status_code == 200 and r.json()["outcome"] == "The CA kept it Pending in IMS (SIMULATED)."
    assert statuses(client)[W1] == "resolved"
    assert client.get("/api/cases").json()["readiness"] == {"resolved": 1, "total": 8}


def test_double_click_and_stale_hash_get_409_and_send_nothing(client):
    sha = case(client, W1)["waiting"]["sha256"]
    assert client.post(f"/api/cases/{W1}/approve", json={"approve": True, "sha256": sha}).status_code == 200
    r = client.post(f"/api/cases/{W1}/approve", json={"approve": True, "sha256": sha})
    assert r.status_code == 409 and len(case(client, W1)["outbox"]) == 1
    w = to_ca_from_reply(client)
    stale = {"choice": "pending", "note": "", "reason": "", "not_applicable": [], "sha256": "0" * 64}
    assert client.post(f"/api/cases/{W1}/decide", json=stale).status_code == 409
    assert case(client, W1)["waiting"] == w


def to_ca_from_reply(c):
    c.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": run_id(c)})
    approve(c, W1)
    return case(c, W1)["waiting"]


def test_closed_without_reason_is_422(client):
    to_ca(client)
    r = decide(client, W1, "closed")
    assert r.status_code == 422 and "reason" in r.json()["detail"]
    assert decide(client, W1, "closed", reason="Duplicate").json()["outcome"] == "Closed by the CA: Duplicate"


def test_reply_and_day_in_the_wrong_state_are_409(client):
    assert client.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": run_id(client)}).status_code == 409
    assert client.post(f"/api/cases/{W1}/day", json={"run": run_id(client)}).status_code == 409
    assert decide(client, W1, "pending").status_code == 409


def test_unknown_case_is_404_also_after_reset(client):
    assert client.get("/api/cases/W9:nope").status_code == 404
    assert client.post("/api/cases/W9:nope/approve", json={"approve": True, "sha256": "x"}).status_code == 404
    approve(client, W1)
    assert client.post("/api/reset").status_code == 200
    assert statuses(client)[W1] == "waiting_approval" and case(client, W1)["outbox"] == []


def test_case_detail_has_facts_and_cited_rules(client):
    d = case(client, W1)
    assert d["facts"]["invoice_no"] == "CP/7781" and d["rules"][0]["id"] == "ims.treatment"
    assert d["rules"][0]["title"] and d["rules"][0]["citations"] and d["voice_replies"] == []


def test_day_passes_lets_a_supplier_fix_it(client):
    approve(client, "W2:B029")
    assert statuses(client)["W2:B029"] == "waiting_supplier"
    r = client.post("/api/cases/W2:B029/day", json={"run": run_id(client)})
    assert r.status_code == 200 and r.json()["outcome"].startswith("Supplier fixed it")
    assert statuses(client)["W2:B029"] == "resolved"
    # the supplier's GSTR-1A adds an IMS record the downloaded GSTR-2B lacks: the IMS board still opens
    assert client.get("/api/ims").status_code == 200


def test_declined_case_is_not_ready(client):
    approve(client, W1, yes=False)
    assert statuses(client)[W1] == "declined"
    assert client.get("/api/cases").json()["readiness"]["resolved"] == 0


def test_telegram_reply_goes_to_the_waiting_case(client):
    approve(client, W1)
    client.app.state.on_message({"from": "4242", "id": "1", "type": "text", "text": TAMIL})
    assert case(client, W1)["waiting"]["action"] == "ca_handoff"
    assert case(client, W1)["voice_replies"] == []


def test_telegram_voice_reply_is_tagged(client, monkeypatch):
    monkeypatch.setattr(live, "heard", lambda m, ch=None: TAMIL)
    approve(client, W1)
    client.app.state.on_message({"from": "4242", "id": "2", "type": "audio", "media_id": "f1", "mime": "audio/ogg"})
    assert case(client, W1)["voice_replies"] == [TAMIL]


def test_telegram_message_with_no_case_waiting_is_ignored(client):
    client.app.state.on_message({"from": "4242", "id": "3", "type": "text", "text": "hello"})
    assert set(statuses(client).values()) == {"waiting_approval"}


def test_failed_voice_note_keeps_the_case_waiting(client, monkeypatch):
    def broken(m, ch=None):
        raise voice.VoiceError("Sarvam HTTP 503")
    monkeypatch.setattr(live, "heard", broken)
    approve(client, W1)
    client.app.state.on_message({"from": "4242", "id": "4", "type": "audio", "media_id": "f2", "mime": "audio/ogg"})
    assert statuses(client)[W1] == "waiting_reply"
    assert "Sarvam HTTP 503" in client.get("/api/cases").json()["last_error"]


def test_only_shop_messages_go_to_telegram():
    sent = []
    send = dashboard.shop_only(lambda item: sent.append(item) or "Telegram text to the demo chat")
    assert send({"voice": False, "text": "to a supplier"}) == "simulated channel (one phone on stage)"
    assert send({"voice": True, "text": "to the shop"}) == "Telegram text to the demo chat"
    assert [i["text"] for i in sent] == ["to the shop"]


def test_clients_show_the_demo_shop_and_greyed_samples(client):
    rows = client.get("/api/clients").json()
    assert rows[0]["active"] is True and all(not r["active"] for r in rows[1:]) and len(rows) == 3


def test_llm_busy_while_reading_a_reply_can_be_retried():
    from gstagent.llm import LLMError
    busy = {"on": True}

    def classify(q, r):
        if busy["on"]:
            raise LLMError("gemini busy (503)")
        return "never_ordered"
    TestClient(mock_app).post("/mock-gstn/reset")
    c = TestClient(dashboard.make_app(classify=classify))
    approve(c, W1)
    r = c.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": run_id(c)})
    assert r.status_code == 502 and "busy" in r.json()["detail"] and statuses(c)[W1] == "needs_retry"
    busy["on"] = False
    assert c.post(f"/api/cases/{W1}/retry").json()["waiting"]["action"] == "ca_handoff"
    assert c.post(f"/api/cases/{W1}/retry").status_code == 409  # nothing failed now


def test_any_failure_reading_a_telegram_reply_keeps_the_listener_alive(client, monkeypatch):
    def boom(m, ch=None):
        raise RuntimeError("unexpected")
    monkeypatch.setattr(live, "heard", boom)
    approve(client, W1)
    client.app.state.on_message({"from": "4242", "id": "5", "type": "audio", "media_id": "f3", "mime": "audio/ogg"})
    assert statuses(client)[W1] == "waiting_reply"
    assert "unexpected" in client.get("/api/cases").json()["last_error"]


def test_the_page_stays_responsive_while_a_voice_note_is_transcribed(client, monkeypatch):
    import threading

    def slow_heard(m, ch=None):  # the page polls while Sarvam is working; it must not wait for the lock
        assert client.get("/api/cases").status_code == 200
        return TAMIL
    monkeypatch.setattr(live, "heard", slow_heard)
    approve(client, W1)
    t = threading.Thread(target=client.app.state.on_message,
                         args=({"from": "4242", "id": "6", "type": "audio", "media_id": "f4", "mime": "audio/ogg"},))
    t.start()
    t.join(timeout=10)
    assert not t.is_alive() and case(client, W1)["voice_replies"] == [TAMIL]


def test_an_old_error_clears_once_a_reply_gets_through(client, monkeypatch):
    def broken(m, ch=None):  # the voice note fails; the typed reply after it gets through
        if m["type"] == "audio":
            raise voice.VoiceError("Sarvam HTTP 503")
        return m["text"]
    monkeypatch.setattr(live, "heard", broken)
    approve(client, W1)
    client.app.state.on_message({"from": "4242", "id": "7", "type": "audio", "media_id": "f5", "mime": "audio/ogg"})
    client.app.state.on_message({"from": "4242", "id": "8", "type": "text", "text": TAMIL})
    assert client.get("/api/cases").json()["last_error"] is None


def test_a_channel_failure_is_a_plain_502_not_a_crash():
    from gstagent.channels import telegram

    def classify(q, r):
        raise telegram.TelegramError("Telegram sendMessage: ConnectError")
    TestClient(mock_app).post("/mock-gstn/reset")
    c = TestClient(dashboard.make_app(classify=classify), raise_server_exceptions=False)
    approve(c, W1)
    r = c.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": run_id(c)})
    assert r.status_code == 502 and "Telegram" in r.json()["detail"] and statuses(c)[W1] == "needs_retry"


def to_w2_ca(c, cid="W2:B031"):  # W2 bill missing from 2B: question, three days, hand-off
    approve(c, cid)
    for _ in range(3):
        c.post(f"/api/cases/{cid}/day", json={"run": run_id(c)})
    approve(c, cid)
    return case(c, cid)["waiting"]


def test_a_tab_left_open_across_reset_cannot_reply_into_the_new_run(client):
    approve(client, W1)
    old = run_id(client)
    client.post("/api/reset")
    approve(client, W1)
    r = client.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": old})
    assert r.status_code == 409 and "reset" in r.json()["detail"]
    assert statuses(client)[W1] == "waiting_reply"
    assert client.post("/api/cases/W2:B029/day", json={"run": old}).status_code == 409


def test_refused_ims_save_tells_the_ca(client, monkeypatch):
    real = TestClient.post
    monkeypatch.setattr(TestClient, "post", lambda self, url, **kw: httpx.Response(503, text="portal down")
                        if str(url).endswith("/ims/save") else real(self, url, **kw))
    to_ca(client)
    r = decide(client, W1, "reject")
    assert r.status_code == 502 and "portal refused" in r.json()["detail"]
    assert statuses(client)[W1] == "waiting_ca"


def test_a_failure_inside_the_agent_after_a_decision_can_be_retried(client, monkeypatch):
    from types import SimpleNamespace
    from gstagent.agent import graph
    to_w2_ca(client)
    real = graph.guard.check
    monkeypatch.setattr(graph.guard, "check", lambda text, allowed: SimpleNamespace(ok=False, unknown=["9"]))
    r = decide(client, "W2:B031", "follow_up")
    assert r.status_code == 502 and statuses(client)["W2:B031"] == "needs_retry"
    monkeypatch.setattr(graph.guard, "check", real)
    assert client.post("/api/cases/W2:B031/retry").json()["waiting"]["action"] == "message"


def test_a_bad_decision_is_still_422(client):
    to_w2_ca(client)
    assert decide(client, "W2:B031", "reject").status_code == 422  # not offered: no IMS record


def test_reset_closes_the_old_case_store(client):
    import sqlite3
    old = client.app.state.scenario["agent"]
    client.post("/api/reset")
    with pytest.raises(sqlite3.ProgrammingError):
        old.conn.execute("select 1")


def test_reset_reuses_live_translations(monkeypatch):
    """Reset took ~40 s live because every draft was translated again; now each text is translated once."""
    calls = []
    monkeypatch.setattr(dashboard.language, "translate", lambda text, lang: calls.append(text) or text)
    monkeypatch.setattr(dashboard.llm, "LAST", None)  # another test may have set it
    TestClient(mock_app).post("/mock-gstn/reset")
    c = TestClient(dashboard.make_app(lang="ta-IN", live_llm=True, classify=lambda q, r: "unclear"))
    first = len(calls)
    assert first and c.get("/api/cases").json()["llm"] is None  # no model has answered in this offline test
    assert c.post("/api/reset").status_code == 200 and len(calls) == first
    TestClient(mock_app).post("/mock-gstn/reset")


def photo(c, name, media_type="image/png"):
    return c.post("/api/bills", content=(dashboard.SAMPLE_BILLS / f"{name}.png").read_bytes(),
                  headers={"content-type": media_type})


def test_bill_photo_opens_a_case_matches_or_asks_for_a_resnap(client):
    r = photo(client, "nandi_missing_in_2b").json()   # not in GSTR-2B: a new W2 case, by its registered name
    assert r["case_id"] == "W2:IMG001" and r["read"]["invoice_no"]["value"] == "NH/2291"
    assert r["rows"][0]["issue"] == "Supplier has not reported this bill"
    titles = [x["title"] for x in client.get("/api/cases").json()["cases"]]
    assert "Nandi Hardware NH/2291" in titles and len(titles) == 9
    assert case(client, "W2:IMG001")["waiting"]["action"] == "message"

    r = photo(client, "chamundi_matches_2b").json()   # the bill the W1 case was waiting for
    assert r["case_id"] is None and r["rows"] == [] and r["matched_case"] == W1

    r = photo(client, "kaveri_wrong_split").json()    # IGST inside one state: re-snap, no bill, no case
    assert r["bill_id"] is None and r["rows"][0]["issue"] == "Photo needs a re-snap"

    r = photo(client, "nandi_missing_in_2b").json()   # sent twice: counted once
    assert r["case_id"] is None and r["rows"][0]["issue"] == "Same bill sent twice"

    client.post("/api/reset")
    assert len(client.get("/api/cases").json()["cases"]) == 8  # Reset forgets the photos


def test_bill_photo_refuses_other_files_and_unknown_photos_offline(client):
    assert photo(client, "nandi_missing_in_2b", "text/plain").status_code == 415
    r = client.post("/api/bills", content=b"not a sample", headers={"content-type": "image/jpeg"})
    assert r.status_code == 502 and "--live" in r.json()["detail"]


def test_recorded_bill_sample_bypasses_live_ocr_but_opens_reconciliation_case(monkeypatch):
    TestClient(mock_app).post("/mock-gstn/reset")
    def live_reader(*_):
        pytest.fail("The recorded sample must not call the live OCR provider")

    monkeypatch.setattr(dashboard.extract, "call_claude", live_reader)
    c = TestClient(dashboard.make_app(lang="en-IN", live_llm=True))
    r = c.post("/api/bills?recorded_sample=true", headers={"content-type": "image/png"},
               content=(dashboard.SAMPLE_BILLS / "nandi_missing_in_2b.png").read_bytes())
    assert r.status_code == 200
    assert r.json()["case_id"] == "W2:IMG001"
    assert r.json()["rows"][0]["issue"] == "Supplier has not reported this bill"
    assert c.post("/api/bills?recorded_sample=true", headers={"content-type": "image/png"},
                  content=b"not the recorded sample").status_code == 502


def test_recorded_bill_sample_is_demo_only(tmp_path):
    c = TestClient(dashboard.make_app(mode="real", db=str(tmp_path / "c.db")))
    assert c.post("/api/bills?recorded_sample=true").status_code == 403


def test_guard_test_blocks_a_changed_amount_and_changes_nothing(client):
    before = case(client, W1)
    r = client.get(f"/api/cases/{W1}/guard-test")
    assert r.status_code == 200, r.text
    g = r.json()
    assert g["real"] == "₹73,160" and g["fake"] == "₹78,160" and g["fake"] in g["text"]
    assert g["blocked"] and g["unknown"] == ["78160"] and not g["approval_still_valid"]
    assert case(client, W1)["waiting"] == before["waiting"]  # the case itself is untouched
    assert approve(client, W1).status_code == 200  # and the real text still approves


def test_guard_test_only_while_an_approval_waits(client):
    approve(client, W1)
    assert client.get(f"/api/cases/{W1}/guard-test").status_code == 409


def test_w1_case_shows_its_deadlines_from_rule_cards(client):
    d = case(client, W1)["deadlines"]
    assert [(x["rule"], x["date"]) for x in d] == [("gst.filing_calendar", "2027-01-22"),   # QRMP quarter's GSTR-3B
                                                     ("itc.time_limit_16_4", "2027-10-22")]  # last return for s.16(4)
    assert d[0]["days_left"] == (demo.date(2027, 1, 22) - demo.TODAY).days


def test_open_w2_case_suggests_holding_the_gst_and_w1_does_not(client):
    assert case(client, "W2:B029")["hold"] == "₹4,320"
    assert case(client, "W2:B032")["hold"] == "₹1,620"  # only the part at risk when the amounts differ
    assert case(client, W1)["hold"] is None


def test_a_public_host_refuses_live_mode(monkeypatch):
    # placeholder settings, so the host check is what refuses, on a machine with no .env too
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:test-token")
    monkeypatch.setenv("TELEGRAM_DEMO_CHAT", "4242")
    with pytest.raises(SystemExit):
        dashboard.main(["--host", "0.0.0.0", "--channel", "telegram"])
    with pytest.raises(SystemExit):
        dashboard.main(["--host", "0.0.0.0", "--live"])


def test_late_bill_photo_is_noted_on_the_w1_case(client):
    photo = (dashboard.SAMPLE_BILLS / "chamundi_matches_2b.png").read_bytes()
    r = client.post("/api/bills", content=photo, headers={"content-type": "image/png"}).json()
    assert r["matched_case"] == W1
    assert case(client, W1)["timeline"][-1]["kind"] == "bill.received"


REAL_2B = {"data": {"gstin": "29KEMPR1791C1ZW", "rtnprd": "112026", "docdata": {"b2b": [{
    "ctin": "29AAAAA0000A1Z5", "trdnm": "Test Supplier", "supfildt": "11-12-2026", "supprd": "112026",
    "inv": [{"inum": "TS/1", "typ": "R", "dt": "05-11-2026", "val": "11800", "pos": "29", "rev": "N", "itcavl": "Y",
             "rsn": "", "items": [{"num": 1, "rt": 18, "txval": 10000, "igst": 0, "cgst": 900, "sgst": 900}]},
            {"inum": "TS/2", "typ": "R", "dt": "09-11-2026", "val": "5900", "pos": "29", "rev": "N", "itcavl": "Y",
             "rsn": "", "txval": "5000", "igst": "0", "cgst": "450", "sgst": "450"}]}]}}}


def test_a_folder_of_real_cases_loads_with_its_own_period_and_staff(tmp_path):
    """A CA's month (fictional here): scenario.json + a purchase register CSV + the portal's 2B JSON. W1 only."""
    import json, shutil, subprocess, sys
    shutil.copy(dashboard.data.DEFAULT_DIR / "profile.json", tmp_path)
    (tmp_path / "scenario.json").write_text(json.dumps({"period": "112026", "today": "2026-12-15", "real": True,
        "receiver": "Ravi (receives goods)", "cancelled": None, "workflows": ["W1"]}))
    (tmp_path / "gstr2b_112026.json").write_text(json.dumps(REAL_2B))
    (tmp_path / "books.csv").write_text("supplier_gstin,supplier_name,invoice_no,invoice_date,taxable_value,rate,igst,cgst,sgst\n"
                                        "29AAAAA0000A1Z5,Test Supplier,TS/2,09-11-2026,5000,18,0,450,450\n")
    code = ("from fastapi.testclient import TestClient; from gstagent import dashboard; "
            "c = TestClient(dashboard.make_app(lang='ta-IN')); cs = c.get('/api/cases').json()['cases']; "
            "f = c.get('/api/cases/' + cs[0]['case_id']).json()['facts']; "
            "print(len(cs), cs[0]['case_id'], f['to'], f['value'], f['period'])")
    env = {**__import__("os").environ, "GSTAGENT_DATA": str(tmp_path)}
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout
    assert out.split() == ["1", "W1:29AAAAA0000A1Z5|TS/1", "Ravi", "(receives", "goods)", "11800", "112026"]
    for args in (["--host", "0.0.0.0"], ["--live"]):  # never public; never a free AI key
        r = subprocess.run([sys.executable, "-m", "gstagent.dashboard", *args], env={**env, "PAID_LLM": "", "LIVE_AI": ""},  # a local .env must not switch live AI on here
                           capture_output=True, text=True, timeout=60)
        assert r.returncode == 2 and ("public host" in r.stderr or "paid AI key" in r.stderr)


def test_w2_amount_mismatch_shows_the_bill_beside_what_the_supplier_filed(client):
    c = case(client, "W2:B032")["compare"]  # Tumkur Steel Works: bill 54,000, filed 45,000
    assert [(r["label"], r["bill"], r["filed"], r["differs"]) for r in c["rows"]] == [
        ("Invoice number", "TSW/1489", "TSW/1489", False),
        ("Date", "26-10-2026", "26-10-2026", False),
        ("Taxable value", "₹54,000", "₹45,000", True),
        ("GST", "₹9,720", "₹8,100", True)]  # GST as filed in GSTR-2B, not worked out from the rate
    assert c["says"] == "The supplier filed taxable value ₹45,000, but the bill says ₹54,000."
    assert case(client, "W2:B029")["compare"] is None  # not reported at all: nothing to put side by side
    assert case(client, W1)["compare"] is None


def test_check_again_looks_at_the_portal_and_counts_towards_the_hand_off(client):
    approve(client, "W2:B031")  # this supplier never files: three looks, then the CA
    for n in (1, 2, 3):
        r = client.post("/api/cases/W2:B031/check", json={"run": run_id(client)})
        assert r.status_code == 200
    assert statuses(client)["W2:B031"] == "waiting_approval"  # the hand-off to the CA, for the owner's OK
    assert client.post("/api/cases/W2:B031/check", json={"run": run_id(client)}).status_code == 409


def test_the_history_says_who_pressed_approve(client):
    approve(client, "W2:B029")
    assert "by the presenter on the demo page" in case(client, "W2:B029")["timeline"][1]["summary"]


def test_the_ims_list_shows_what_to_apply_on_the_real_portal(client):
    assert client.get("/api/ims-list").json()["rows"] == []
    approve(client, W1)
    run = run_id(client)
    client.post(f"/api/cases/{W1}/reply", json={"text": "still coming", "run": run})
    approve(client, W1)                                       # the IMS Pending draft
    rows = client.get("/api/ims-list").json()["rows"]
    assert [(r["invoice_no"], r["action"]) for r in rows] == [("CP/7781", "Pending")]
    assert rows[0]["value"] == "₹73,160" and rows[0]["claim_by"]


def test_the_proof_page_lists_rules_accuracy_and_what_is_simulated(client):
    p = client.get("/api/proof").json()
    assert p["examples"] > 20 and any(c["id"] == "ims.treatment" and c["versions"] == 2 for c in p["cards"])
    assert {r["status"] for r in p["real_or_not"]} >= {"Real", "Simulated", "Never"} and "of 600" in p["published"]
    assert p["accuracy"]["hard"]["baseline_silent_errors"] >= p["accuracy"]["hard"]["silent_errors"]


def test_a_message_sent_by_hand_on_whatsapp_is_recorded_not_sent_again(client):
    w = case(client, "W2:B029")["waiting"]
    r = client.post("/api/cases/W2:B029/approve", json={"approve": True, "sha256": w["sha256"], "by_hand": True})
    assert r.status_code == 200
    assert "sent by hand on WhatsApp" in case(client, "W2:B029")["timeline"][-1]["summary"]
    assert statuses(client)["W2:B029"] == "waiting_supplier"


def test_asking_the_owner_by_phone_needs_telegram(client):
    assert client.post(f"/api/cases/{W1}/ask-owner").status_code == 409


def test_a_day_passes_still_fixes_it_after_a_check_again(client):
    approve(client, "W2:B029")
    client.post("/api/cases/W2:B029/check", json={"run": run_id(client)})
    r = client.post("/api/cases/W2:B029/day", json={"run": run_id(client)})
    assert r.json()["outcome"].startswith("Supplier fixed it")


def test_queue_shows_gst_at_stake_and_open_total(client):
    rows = {x["case_id"]: x["stake"] for x in client.get("/api/cases").json()["cases"]}
    assert rows[W1] == {"label": "GST on the portal bill", "amount": "₹11,160"}  # 2B igst+cgst+sgst
    assert rows["W2:B032"] == {"label": "GST at risk", "amount": "₹1,620"}  # Tumkur: bill ₹9,720, filed ₹8,100
    assert rows["W3:29CHCFC7955B1Z0"] == {"label": "GST on exposed bills", "amount": "₹16,047"}
    assert client.get("/api/cases").json()["at_stake"] == "₹38,637"
    approve(client, "W2:B029")  # Bharath BE/6074: the supplier fixes it after a day, so it leaves the total
    client.post("/api/cases/W2:B029/day", json={"run": run_id(client)})
    r = client.get("/api/cases").json()
    assert r["at_stake"] == "₹34,317"
    assert next(x for x in r["cases"] if x["case_id"] == "W2:B029")["stake"] is None


def test_stake_is_none_without_a_figure():
    assert dashboard.stake("W1", {}) is None
    assert dashboard.stake("W2", {"at_risk": "0"}) is None


def test_the_ims_row_of_a_case_carries_its_advice_and_latest_reply(client):
    row = next(r for r in client.get("/api/ims").json()["rows"] if r["key"] == W1[3:])
    assert row["case_id"] == W1 and row["last_reply"] is None
    assert row["recommendation"].startswith("Unrecognised purchase") and "IMS Pending" in row["recommendation"]
    to_ca(client)
    row = next(r for r in client.get("/api/ims").json()["rows"] if r["key"] == W1[3:])
    assert row["last_reply"]  # what the shop said, in its own words
    assert "case_id" not in client.get("/api/ims").json()["rows"][0]  # a record with no case has no advice


# --- one supplier, one message ------------------------------------------------------------------------------------
BE1, BE2 = "W2:B029", "W2:B030"  # two bills from Bharath Electricals that it has not reported


def test_two_bills_of_one_supplier_share_one_message(client):
    first, second = case(client, BE1)["waiting"], case(client, BE2)["waiting"]
    assert first["sha256"] == second["sha256"]  # the same exact text, so one approval can cover both
    assert "BE/6074" in first["text_en" if first["text_en"] else "text"] and "BE/5633" in (first["text_en"] or first["text"])
    assert case(client, BE1)["also"] == ["BE/5633"] and case(client, BE2)["also"] == ["BE/6074"]
    assert case(client, W1)["also"] == []


def test_the_case_list_shows_which_bills_share_one_message(client):
    rows = {r["case_id"]: r for r in client.get("/api/cases").json()["cases"]}
    assert rows[BE1]["also"] == ["BE/5633"] and rows[BE2]["also"] == ["BE/6074"] and rows[W1]["also"] == []


def test_approving_one_covers_both_and_sends_once(client):
    approve(client, BE1)
    assert statuses(client)[BE1] == statuses(client)[BE2] == "waiting_supplier"
    sent = [m for m in client.get("/api/conversations").json()["messages"]
            if m["direction"] == "sent" and m["case_id"] in (BE1, BE2)]
    assert [m["case_id"] for m in sent] == [BE1]
    assert any("in one message with BE/6074" in e["summary"] for e in case(client, BE2)["timeline"])


def test_declining_the_shared_message_declines_both(client):
    approve(client, BE2, yes=False)
    assert statuses(client)[BE1] == statuses(client)[BE2] == "declined"


def test_a_follow_up_asks_about_its_own_bill_only(client):
    approve(client, BE2)
    for _ in range(3):  # "Check again" while the supplier has not filed
        client.post(f"/api/cases/{BE2}/check", json={"run": run_id(client)})
    approve(client, BE2)  # the hand-off
    decide(client, BE2, "follow_up")
    w = case(client, BE2)["waiting"]
    assert "BE/5633" in (w["text_en"] or w["text"]) and "BE/6074" not in (w["text_en"] or w["text"])


def test_the_owner_sees_the_shared_message_once(client):
    drafts = [c for c in client.get("/api/owner?lang=en-IN").json()["cards"] if c.get("case_id") in (BE1, BE2)]
    assert len(drafts) == 1 and drafts[0]["invoice_no"] == "BE/5633, BE/6074"


def test_page_is_rechecked_but_built_files_are_kept(client, tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<p>hi</p>")
    (tmp_path / "sw.js").write_text("//")
    (tmp_path / "assets" / "app-abc123.js").write_text("//")
    monkeypatch.setattr(dashboard, "DIST", tmp_path)
    c = TestClient(dashboard.make_app(lang="ta-IN"))
    assert c.get("/").headers["cache-control"] == "no-cache"
    assert c.get("/sw.js").headers["cache-control"] == "no-cache"
    assert "immutable" in c.get("/assets/app-abc123.js").headers["cache-control"]


@pytest.fixture
def live_client(monkeypatch):
    from gstagent import live_ai
    monkeypatch.setattr(live_ai, "BUDGET", live_ai.Budget(daily=50, per_client=25))
    TestClient(mock_app).post("/mock-gstn/reset")
    yield TestClient(dashboard.make_app(lang="ta-IN", live_ai=True))
    TestClient(mock_app).post("/mock-gstn/reset")


def test_ask_says_which_ai_answered_when_live_ai_is_on(live_client, monkeypatch):
    monkeypatch.setattr(assistant, "ask_json", lambda *a, **k: '{"intent": "needs_me", "name": ""}')
    monkeypatch.setattr(llm, "LAST", "gemini test-model")
    r = live_client.post("/api/ask", json={"question": "kitna kaam baki hai", "lang": "en-IN"}).json()
    assert r["live"] and r["answered_by"].startswith("gemini test-model") and r["intent"] == "needs_me"


def test_ask_falls_back_to_keywords_and_says_so_when_the_ai_errors(live_client, monkeypatch):
    def busy(*a, **k):
        raise llm.Busy("slow")
    monkeypatch.setattr(assistant, "ask_json", busy)
    r = live_client.post("/api/ask", json={"question": "what needs me", "lang": "en-IN"})
    assert r.status_code == 200 and r.json()["answered_by"] == "keyword match (AI busy)" and r.json()["text"]


def test_ask_says_when_the_daily_budget_is_spent(live_client, monkeypatch):
    from gstagent import live_ai
    monkeypatch.setattr(live_ai, "BUDGET", live_ai.Budget(daily=0))
    r = TestClient(dashboard.make_app(lang="ta-IN", live_ai=True)).post("/api/ask", json={"question": "what needs me", "lang": "en-IN"})
    assert r.json()["answered_by"] == "keyword match (AI limit reached today)" and not r.json()["live"]


def test_a_typed_reply_the_script_does_not_know_is_read_by_the_ai_and_the_timeline_says_who(live_client, monkeypatch):
    from gstagent.agent import reply
    monkeypatch.setattr(reply, "classify", lambda q, r: "never_ordered")
    monkeypatch.setattr(llm, "LAST", "gemini test-model")
    approve(live_client, W1)
    r = live_client.post(f"/api/cases/{W1}/reply", json={"text": "order nahi diya tha bhai", "run": run_id(live_client)})
    assert r.status_code == 200
    events = [e for e in case(live_client, W1)["timeline"] if e["kind"] == "reply.read_by"]
    assert events and events[0]["summary"] == "Read by gemini test-model"


def test_a_scripted_reply_is_never_sent_to_the_ai_and_leaves_no_note(live_client, monkeypatch):
    from gstagent.agent import reply

    def boom(*a):
        raise AssertionError("the AI must not be called")
    monkeypatch.setattr(reply, "classify", boom)
    approve(live_client, W1)
    assert live_client.post(f"/api/cases/{W1}/reply", json={"text": TAMIL, "run": run_id(live_client)}).status_code == 200
    assert not [e for e in case(live_client, W1)["timeline"] if e["kind"] == "reply.read_by"]


def test_live_ai_off_changes_nothing(client):
    r = client.post("/api/ask", json={"question": "what needs me", "lang": "en-IN"}).json()
    assert "answered_by" not in r and not r["live"]


def test_cases_come_in_money_order_with_a_reason(client):
    rows = client.get("/api/cases").json()["cases"]
    assert sorted(r["rank"] for r in rows) == list(range(len(rows)))
    assert all(r["why_first"] for r in rows) and not any("stake_amount" in r or "claim_by" in r for r in rows)
    assert min(rows, key=lambda r: r["rank"])["status"] in ("waiting_approval", "waiting_ca", "needs_retry")


def test_a_supplier_page_has_the_filing_record_and_a_hold(client):
    vs = client.get("/api/suppliers").json()["suppliers"]
    name = next(v["supplier"] for v in vs if Decimal(v["at_risk"]) > 0)
    got = client.get(f"/api/suppliers/{name}").json()
    assert Decimal(got["hold"]) >= 0
    assert got["filing"]["simulated"] is True and got["filing"]["registration"] in ("Active", "Cancelled")


def sample_notice(c):
    return c.get("/api/notices/samples/drc01c_sample").content


def test_a_notice_is_read_listed_and_marked_ready_on_the_exact_draft_shown(client):
    got = client.post("/api/notices", content=sample_notice(client), headers={"content-type": "image/png"}).json()
    assert got["id"] == "N001" and got["form"] == "DRC-01C" and got["adds_up"] is True and got["ready"] is None
    assert client.get("/api/notices").json()["notices"][0]["reference_no"] == "ZD2911260012345"
    assert client.get("/api/notices/N001").json()["cover_sha256"] == got["cover_sha256"]
    bad = client.post("/api/notices/N001/ready", json={"sha256": "0" * 64})
    assert bad.status_code == 409 and "changed" in bad.json()["detail"]
    done = client.post("/api/notices/N001/ready", json={"sha256": got["cover_sha256"]}).json()
    assert done["ready"]["sha256"] == got["cover_sha256"]
    audit = client.get("/api/audit").json()
    assert [e["case_id"] for e in audit["events"] if e["kind"] == "ca.notice_ready"] == ["NOTICE:N001"]
    assert client.post("/api/audit/verify", json=audit).json()["ok"] is True


def test_an_unknown_notice_and_a_wrong_file_are_refused(client):
    assert client.get("/api/notices/N999").status_code == 404
    assert client.post("/api/notices", content=b"x", headers={"content-type": "text/plain"}).status_code == 415
    assert client.post("/api/notices", content=b"x", headers={"content-type": "image/png"}).status_code == 502  # offline: not the sample


def test_an_assistant_cannot_mark_a_notice_ready(client):
    got = client.post("/api/notices", content=sample_notice(client), headers={"content-type": "image/png"}).json()
    r = client.post("/api/notices/N001/ready", json={"sha256": got["cover_sha256"]}, headers={"x-vouchsafe-role": "assistant"})
    assert r.status_code == 403


def test_every_supplier_gstin_is_checked_once_and_recorded(client):
    got = client.post("/api/suppliers/check").json()
    assert got["simulated"] is True and got["rows"] and all(r["valid"] in (True, False) for r in got["rows"])
    names = [r["gstin"] for r in got["rows"]]
    assert len(names) == len(set(names))
    cp = next(r for r in got["rows"] if r["gstin"] == "29CHCFC7955B1Z0")
    assert (cp["registration"], cp["since"]) == ("Cancelled", "2026-07-01")
    audit = client.get("/api/audit").json()
    assert [e["case_id"] for e in audit["events"] if e["kind"] == "ca.gstins_checked"] == ["SUPPLIERS"]
    assert client.post("/api/audit/verify", json=audit).json()["ok"] is True


def test_an_assistant_cannot_run_the_gstin_check(client):
    assert client.post("/api/suppliers/check", headers={"x-vouchsafe-role": "assistant"}).status_code == 403


def test_a_staged_ims_choice_can_be_undone_and_each_step_is_in_the_audit_trail(client):
    key = next(r["key"] for r in client.get("/api/ims").json()["rows"] if r["action"] == "NO_ACTION" and "locked" not in r)
    assert client.post("/api/ims/undo", json={"key": key}).status_code == 404
    assert client.post("/api/ims", json={"key": key, "action": "ACCEPTED"}).status_code == 200
    rows = client.post("/api/ims/undo", json={"key": key}).json()["rows"]
    assert next(r for r in rows if r["key"] == key).get("queue") in (None, "")
    client.post("/api/ims", json={"key": key, "action": "ACCEPTED"})
    client.post("/api/ims/push")
    late = client.post("/api/ims/undo", json={"key": key})
    assert late.status_code == 409 and "already saved" in late.json()["detail"]
    audit = client.get("/api/audit").json()
    kinds = [e["kind"] for e in audit["events"] if e["case_id"] == f"IMS:{key}"]
    assert kinds == ["ca.ims_queued", "ca.ims_undone", "ca.ims_queued", "ca.ims_pushed"]
    assert client.post("/api/audit/verify", json=audit).json()["ok"] is True


def test_an_assistant_cannot_undo_an_ims_choice(client):
    assert client.post("/api/ims/undo", json={"key": "x"}, headers={"x-vouchsafe-role": "assistant"}).status_code == 403


def test_deadlines_carry_the_msme_list(client):
    got = client.get("/api/deadlines").json()["msme"]
    assert set(got) == {"rows", "excluded"}


def test_voice_typing_needs_audio_and_is_off_in_the_offline_demo(client):
    assert client.post("/api/transcribe", content=b"x", headers={"content-type": "text/plain"}).status_code == 415
    assert client.post("/api/transcribe", content=b"", headers={"content-type": "audio/webm"}).status_code == 413
    assert client.post("/api/transcribe", content=b"x" * 2_000_000, headers={"content-type": "audio/webm"}).status_code == 413
    r = client.post("/api/transcribe", content=b"x", headers={"content-type": "audio/webm"})
    assert r.status_code == 503 and "Type instead" in r.json()["detail"]


def test_voice_typing_with_live_ai_returns_the_words_and_spends_the_allowance(live_client, monkeypatch):
    from gstagent.channels import voice
    monkeypatch.setattr(voice, "transcribe", lambda audio, mime: ("what needs me ", "en-IN"))
    r = live_client.post("/api/transcribe", content=b"x", headers={"content-type": "audio/webm;codecs=opus"})
    assert r.status_code == 200 and r.json() == {"text": "what needs me"}


def test_voice_typing_says_so_when_the_daily_allowance_is_spent(monkeypatch):
    from gstagent import live_ai
    monkeypatch.setattr(live_ai, "BUDGET", live_ai.Budget(daily=0))
    c = TestClient(dashboard.make_app(lang="ta-IN", live_ai=True))
    assert c.post("/api/transcribe", content=b"x", headers={"content-type": "audio/webm"}).status_code == 429


def test_the_telegram_demo_uses_recorded_texts_before_the_ai(monkeypatch):
    """With the phone on (--channel telegram), the demo still uses its recorded translations and reads its scripted
    replies by rule: starting 15 clients must not spend a live AI call on them (a free tier refuses the burst)."""
    from gstagent.agent import demo as agent_demo
    called = []
    monkeypatch.setattr(dashboard.language, "translate", lambda text, lang: called.append("translate") or text)
    monkeypatch.setattr(dashboard.reply, "classify", lambda q, text: called.append("classify") or "unclear")
    TestClient(mock_app).post("/mock-gstn/reset")
    c = TestClient(dashboard.make_app(lang="hi-IN", channel="telegram"))
    cid, w = next((x["case_id"], c.get(f"/api/cases/{x['case_id']}").json()["waiting"])
                  for x in c.get("/api/cases").json()["cases"] if x["case_id"].startswith("W1:"))
    assert w["text"] != w["text_en"]  # the recorded Hindi
    run = c.get("/api/cases").json()["run"]
    c.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": w["sha256"]}).raise_for_status()
    c.post(f"/api/cases/{cid}/reply", json={"run": run, "text": agent_demo.REPLIES["hi-IN"]}).raise_for_status()
    assert called == []
    c.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": c.get(f"/api/cases/{cid}").json()["waiting"]["sha256"]})
    assert called == []  # the hand-off to the CA is recorded too


def test_ask_audio_reads_only_the_guarded_answer_and_caches(live_client, monkeypatch):
    monkeypatch.setattr(assistant, "ask_json", lambda *a, **k: '{"intent":"needs_me","name":""}')
    heard = []
    monkeypatch.setattr(dashboard.voice, "speak", lambda text, lang: heard.append((text, lang)) or b"OggS")
    a = live_client.post("/api/ask", json={"question": "What needs me?", "lang": "en-IN"}).json()
    assert a["voice_id"]
    path = "/api/ask/audio/" + a["voice_id"]
    assert live_client.post(path, headers={dashboard.USER_HEADER: "another user"}).status_code == 404
    assert live_client.post("/api/ask/audio/unissued").status_code == 404
    for _ in range(2):
        r = live_client.post(path, json={"text": "invented tax figure"})
        assert r.status_code == 200 and r.content == b"OggS"
        assert r.headers["cache-control"] == "no-store"
    assert heard == [(a["text"], a["lang"])]


def test_ask_audio_fails_closed_when_voice_unavailable(live_client, monkeypatch):
    monkeypatch.setattr(assistant, "ask_json", lambda *a, **k: '{"intent":"due","name":""}')
    def fail(*a):
        raise dashboard.voice.VoiceError("provider error with sensitive text")
    monkeypatch.setattr(dashboard.voice, "speak", fail)
    a = live_client.post("/api/ask", json={"question": "When due?"}).json()
    r = live_client.post("/api/ask/audio/" + a["voice_id"])
    assert r.status_code == 502 and "sensitive text" not in r.text


def test_offline_ask_does_not_issue_paid_voice_token(client):
    a = client.post("/api/ask", json={"question": "What needs me?"}).json()
    assert a["text"] and a["voice_id"] is None


def test_notice_and_return_audio_read_the_displayed_checked_text(live_client, monkeypatch):
    heard = []
    monkeypatch.setattr(dashboard.voice, "speak", lambda text, lang: heard.append((text, lang)) or b"OggS")
    n = live_client.post("/api/notices", content=sample_notice(live_client), headers={"content-type":"image/png"}).json()
    assert n["reply"]["explanation"] in n["voice_text"] and n["adds_up_text"] in n["voice_text"]
    assert live_client.post("/api/ask/audio/" + n["voice_id"]).status_code == 200
    rb = live_client.get("/api/readback").json()
    assert rb["voice_id"]
    assert live_client.post("/api/ask/audio/" + rb["voice_id"]).status_code == 200
    assert heard == [(n["voice_text"], "en-IN"), (rb["text"], rb["lang"])]
    assert not rb["confirmed"]
    assert n["ready"] is None
