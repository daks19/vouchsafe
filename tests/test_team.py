"""Team and roles: an assistant works the CA's clients but cannot approve; an owner sees one client, read-only."""

from fastapi.testclient import TestClient

from test_workspaces import NEW, REGISTER, W1, real, signed_up, ws


def join(app, email, name, code=""):
    c = TestClient(app)
    r = c.post("/api/auth/signup", json={"email": email, "name": name, "password": "longpass1", "code": code})
    assert r.status_code == 200, r.text
    return c


def test_an_assistant_works_cases_but_only_the_ca_approves_and_the_history_names_who(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNUP_CODES", "secret")
    app = real(tmp_path)
    ca = signed_up_with_code(app)
    cid = ca.post("/api/clients/sample").json()["id"]
    assert ca.post("/api/team", json={"email": "Priya@CA.in", "role": "assistant"}).json()["members"][0]["joined"] is False
    priya = join(app, "priya@ca.in", "Priya")  # invited: no sign-up code needed
    assert [(c["id"], c["role"]) for c in priya.get("/api/clients").json()] == [(cid, "assistant")]
    # the case says who may press: the page offers an assistant no button the server would refuse
    assert priya.get(ws(cid, f"cases/{W1}")).json()["can_approve"] is False
    assert ca.get(ws(cid, f"cases/{W1}")).json()["can_approve"] is True
    w = priya.get(ws(cid, f"cases/{W1}")).json()["waiting"]
    refused = priya.post(ws(cid, f"cases/{W1}/approve"), json={"approve": True, "sha256": w["sha256"]})
    assert refused.status_code == 403 and "Only the CA approves" in refused.json()["detail"]
    assert priya.post(ws(cid, "ims/push")).status_code == 403
    assert ca.post(ws(cid, f"cases/{W1}/approve"), json={"approve": True, "sha256": w["sha256"]}).status_code == 200
    run = priya.get(ws(cid, f"cases/{W1}")).json()["run"]
    assert priya.post(ws(cid, f"cases/{W1}/reply"), json={"run": run, "text": "Not ordered"}).status_code == 200
    said = [e["summary"] for e in ca.get(ws(cid, f"cases/{W1}")).json()["timeline"]]
    assert any("CA (a@ca.in) on the dashboard" in x for x in said)                      # the CA approved
    assert any("Priya (priya@ca.in, assistant)" in x for x in said)                      # the assistant typed the reply
    assert ca.get("/api/team").json()["members"][0] == {"email": "priya@ca.in", "role": "assistant", "client_id": None,
                                                        "client": None, "name": "Priya", "joined": True}
    ca.delete("/api/team/priya@ca.in")
    assert priya.get("/api/clients").json() == [] and priya.get(ws(cid, "cases")).status_code == 404


def signed_up_with_code(app):
    c = TestClient(app)
    assert c.post("/api/auth/signup", json={"email": "a@ca.in", "name": "CA", "password": "longpass1",
                                            "code": "secret"}).status_code == 200
    return c


def test_an_owner_sees_only_their_client_and_changes_nothing(tmp_path):
    app = real(tmp_path)
    ca = signed_up(app)
    theirs = ca.post("/api/clients/sample").json()["id"]
    other = ca.post("/api/clients", json=NEW).json()["id"]
    assert ca.post("/api/team", json={"email": "owner@shop.in", "role": "owner"}).status_code == 400  # which client?
    ca.post("/api/team", json={"email": "owner@shop.in", "role": "owner", "client_id": theirs})
    owner = join(app, "owner@shop.in", "Lakshmi")
    assert [c["id"] for c in owner.get("/api/clients").json()] == [theirs]
    assert owner.get(ws(theirs, "cases")).status_code == 200 and owner.get(ws(other, "cases")).status_code == 404
    assert {c["role"] for c in owner.get("/api/clients").json()} == {"owner"}  # the app opens their own screen
    assert owner.get(ws(theirs, "owner")).json()["can_send"] is False and ca.get(ws(theirs, "owner")).json()["can_send"] is True
    w = owner.get(ws(theirs, f"cases/{W1}")).json()["waiting"]
    r = owner.post(ws(theirs, f"cases/{W1}/approve"), json={"approve": True, "sha256": w["sha256"]})
    assert r.status_code == 403 and "read-only" in r.json()["detail"]
    assert owner.post(ws(theirs, "rules/ewb.pin"), json={"inputs": {"pin": "570001"}}).status_code == 200  # a calculation
    assert owner.put(f"/api/clients/{other}/books", content=REGISTER).status_code == 404
    assert ca.post("/api/team", json={"email": "a@ca.in", "role": "assistant"}).status_code == 400   # not yourself
    stranger = signed_up(app, "b@ca.in")
    assert stranger.get(ws(theirs, "cases")).status_code == 404


def test_the_practice_demo_can_be_tried_as_an_assistant(tmp_path):
    from test_practice_server import case_rows, ids, practice_app, visitor

    c = visitor(practice_app(tmp_path))
    cid = next(v for k, v in ids(c).items() if k.startswith("Sri Lakshmi"))
    case = next(k for k, v in case_rows(c, cid).items() if v == "waiting_approval")
    w = c.get(ws(cid, f"cases/{case}")).json()["waiting"]
    assert c.post("/api/demo/as", json={"role": "assistant"}).json() == {"acting": "assistant"}
    assert c.get(ws(cid, "settings")).json()["role"] == "assistant" and c.get("/api/team").json()["acting"] == "assistant"
    assert c.post(ws(cid, f"cases/{case}/approve"), json={"approve": True, "sha256": w["sha256"]}).status_code == 403
    c.post("/api/demo/as", json={"role": "ca"})
    assert c.post(ws(cid, f"cases/{case}/approve"), json={"approve": True, "sha256": w["sha256"]}).status_code == 200
