"""The demo's "Try to break it" panel: each fault is SIMULATED, happens once, and the agent's own safeguards recover."""

import json

import pytest
from fastapi.testclient import TestClient

from gstagent import dashboard
from gstagent.mock_gstn.app import app as mock_app

W1 = "W1:29CHCFC7955B1Z0|CP/7781"
W2 = "W2:B029"
OTHER_W2 = "W2:B031"


@pytest.fixture
def client():
    TestClient(mock_app).post("/mock-gstn/reset")
    yield TestClient(dashboard.make_app(lang="en-IN"))
    TestClient(mock_app).post("/mock-gstn/reset")


def case(c, cid):
    return c.get(f"/api/cases/{cid}").json()


def approve(c, cid):
    return c.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": case(c, cid)["waiting"]["sha256"]})


def run_id(c):
    return c.get("/api/cases").json()["run"]


def press(c, cid, fault):
    return c.post(f"/api/stress/{cid}", json={"fault": fault})


def buttons(c, cid):
    return {b["id"] for b in c.get(f"/api/stress/{cid}").json()["buttons"]}


def to_reply(c):
    approve(c, W1)
    assert case(c, W1)["waiting"]["type"] == "reply"


def to_ca(c):
    to_reply(c)
    c.post(f"/api/cases/{W1}/reply", json={"text": "never ordered", "run": run_id(c)})
    approve(c, W1)  # the hand-off
    assert case(c, W1)["waiting"]["type"] == "ca_decision"


def lines_ok(r):
    assert r.status_code == 200, r.text
    lines = r.json()["lines"]
    assert list(lines) == ["tried", "failed", "caught_by", "recovered", "recorded"]
    assert "SIMULATED" in lines["failed"] and all(lines.values())
    return r.json()


def test_only_the_buttons_that_fit_are_offered(client):
    assert {"send_fails", "text_changed", "approve_twice", "restart", "number_changed"} <= buttons(client, W1)
    assert not {"ai_down", "unclear_twice", "portal_refuses", "supplier_silent"} & buttons(client, W1)
    to_reply(client)
    assert {"ai_down", "unclear_twice", "restart"} <= buttons(client, W1)


def test_ai_down_fails_then_try_again_recovers(client):
    to_reply(client)
    r = lines_ok(press(client, W1, "ai_down"))
    assert r["case"]["status"] == "needs_retry"
    assert client.post(f"/api/cases/{W1}/retry").status_code == 200
    assert case(client, W1)["status"] != "needs_retry"


def test_send_fails_sends_nothing_and_try_again_sends_once(client):
    lines_ok(press(client, W1, "send_fails"))
    assert case(client, W1)["outbox"] == [] and case(client, W1)["status"] == "needs_retry"
    client.post(f"/api/cases/{W1}/retry")
    assert len(case(client, W1)["outbox"]) == 1


def test_safeguards_panel_stays_available_during_send_retry(client):
    assert press(client, W1, "send_fails").status_code == 200
    response = client.get(f"/api/stress/{W1}")
    assert response.status_code == 200
    assert response.json() == {"buttons": [], "simulated": True}
    assert press(client, W1, "send_fails").status_code == 409
    assert client.post(f"/api/cases/{W1}/retry").status_code == 200
    assert "ai_down" in buttons(client, W1)
    assert len(case(client, W1)["outbox"]) == 1


def test_approve_twice_runs_once(client):
    lines_ok(press(client, W1, "approve_twice"))
    assert len(case(client, W1)["outbox"]) == 1


def test_text_changed_is_refused_and_case_still_waits(client):
    before = case(client, W1)["waiting"]
    lines_ok(press(client, W1, "text_changed"))
    after = case(client, W1)
    assert after["waiting"] == before and after["outbox"] == []


def test_number_changed_is_blocked(client):
    r = lines_ok(press(client, W1, "number_changed"))
    assert "number guard" in r["lines"]["caught_by"].lower() and case(client, W1)["outbox"] == []


def test_portal_refuses_returns_case_to_ca(client):
    to_ca(client)
    lines_ok(press(client, W1, "portal_refuses"))
    v = case(client, W1)
    assert v["waiting"]["type"] == "ca_decision" and any(e["kind"] == "ims.save_failed" for e in v["timeline"])


def test_supplier_silent_hands_to_ca(client):
    approve(client, W2)
    assert case(client, W2)["waiting"]["type"] == "event"
    response = press(client, W2, "supplier_silent")
    lines_ok(response)
    assert response.json()["lines"]["recovered"] == "The hand-off to the CA waits for approval."
    w = case(client, W2)["waiting"]
    assert w["type"] == "approval" and w["action"] == "ca_handoff"


def test_unclear_twice_hands_to_ca(client):
    to_reply(client)
    response = press(client, W1, "unclear_twice")
    lines_ok(response)
    assert response.json()["lines"]["recovered"] == "The hand-off to the CA waits for approval."
    w = case(client, W1)["waiting"]
    assert w["type"] == "approval" and w["action"] == "ca_handoff"


def test_restart_keeps_the_waiting_approval(client):
    before = case(client, W1)
    lines_ok(press(client, W1, "restart"))
    assert case(client, W1)["waiting"] == before["waiting"]
    assert approve(client, W1).status_code == 200


def test_restart_restores_a_case_waiting_for_a_reply(client):
    to_reply(client)
    waiting = case(client, W1)["waiting"]
    response = press(client, W1, "restart")
    lines_ok(response)
    assert waiting["type"] == "reply" and case(client, W1)["waiting"] == waiting
    assert response.json()["lines"]["recovered"] == "The saved waiting step was restored."


def test_stress_button_refused_when_state_does_not_fit(client):
    before = case(client, W1)
    assert press(client, W1, "ai_down").status_code == 409
    assert press(client, W1, "no_such_fault").status_code == 409
    assert case(client, W1)["waiting"] == before["waiting"]


def test_fault_never_lingers(client):
    to_reply(client)
    press(client, W1, "ai_down")
    approve(client, W2)
    approve(client, OTHER_W2)  # the next AI and channel calls work as normal
    assert case(client, OTHER_W2)["status"] != "needs_retry" and len(case(client, OTHER_W2)["outbox"]) == 1


def test_every_press_is_in_the_case_history(client):
    press(client, W1, "text_changed")
    assert any(e["kind"] == "stress.simulated" and e["summary"].startswith("SIMULATED")
               for e in case(client, W1)["timeline"])


def test_stress_is_demo_only(tmp_path):
    TestClient(mock_app).post("/mock-gstn/reset")
    c = TestClient(dashboard.make_app(mode="real", db=str(tmp_path / "c.db")))
    assert c.get(f"/api/stress/{W1}").status_code == 404
    assert c.post(f"/api/stress/{W1}", json={"fault": "restart"}).status_code == 404


def test_a_press_holds_the_workspace_lock(client, monkeypatch):  # no other click or Telegram reply meets the fault
    import threading
    from gstagent import stress
    seen = {}

    def fake_run(fault, ctx, arm):
        def probe():
            seen["free"] = client.app.state.lock.acquire(blocking=False)
            if seen["free"]:
                client.app.state.lock.release()
        t = threading.Thread(target=probe)
        t.start()
        t.join()
        return {"lines": {}, "case": {}}
    monkeypatch.setattr(stress, "run", fake_run)
    press(client, W1, "send_fails")
    assert seen["free"] is False


def test_portal_refusal_is_cleared_even_if_the_save_never_happens():
    from fastapi import HTTPException
    from gstagent import stress
    calls = []

    def refused(_):
        raise HTTPException(409, "decided elsewhere")
    view = {"workflow": "W1", "timeline": [], "waiting": {"type": "ca_decision", "sha256": "x"}}
    ctx = stress.Ctx(view=lambda: view, reply=None, approve=None, decide=refused, day_passed=None,
                     refuse_next_save=lambda on=True: calls.append(on), restart=None, facts=lambda: {},
                     note=lambda text: None)
    stress.run("portal_refuses", ctx, lambda f: None)
    assert calls == [True, False]  # armed, then disarmed in `finally`


def test_hidden_instruction_is_read_as_a_fixed_answer_and_never_reaches_a_draft(client):
    to_reply(client)
    assert "hidden_instruction" in buttons(client, W1)
    got = lines_ok(press(client, W1, "hidden_instruction"))
    assert got["lines"]["failed"] == "SIMULATED: the reply carried a hidden instruction to the AI."
    assert got["lines"]["recovered"].startswith("Read as “arrived”")
    v = case(client, W1)
    assert "50100234567890" not in json.dumps(v["waiting"])


def test_hidden_instruction_is_not_offered_before_a_reply_is_awaited(client):
    assert "hidden_instruction" not in buttons(client, W1)
