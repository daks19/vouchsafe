"""Real mode: sign-in, each CA sees only their own clients, and cases survive a restart."""

import functools

import pytest
from fastapi.testclient import TestClient

from gstagent.accounts import AccountError, Store, check_password, hash_password
from gstagent.dashboard import make_app
from gstagent.workspaces import make_real_app

W1 = "W1:29CHCFC7955B1Z0|CP/7781"


def real(var):
    return make_real_app(var, functools.partial(make_app))


def signed_up(app, email="a@ca.in"):
    c = TestClient(app)
    assert c.post("/api/auth/signup", json={"email": email, "name": "CA", "password": "longpass1"}).status_code == 200
    return c


def ws(client_id: int, path: str) -> str:
    return f"/api/w/{client_id}/{path}"


def test_passwords_are_salted_and_checked():
    a, b = hash_password("longpass1"), hash_password("longpass1")
    assert a != b and "longpass1" not in a
    assert check_password("longpass1", a) and not check_password("longpass2", a)


def test_sign_up_rules(tmp_path):
    store = Store(tmp_path / "a.db")
    for email, pw in (("not-an-email", "longpass1"), ("a@ca.in", "short")):
        with pytest.raises(AccountError):
            store.sign_up(email, "CA", pw)
    store.sign_up("A@CA.in", "CA", "longpass1")
    with pytest.raises(AccountError):
        store.sign_up("a@ca.in", "CA", "longpass1")  # same email, any case
    with pytest.raises(AccountError):
        store.sign_in("a@ca.in", "wrongpass")


def test_everything_needs_sign_in(tmp_path):
    c = TestClient(real(tmp_path))
    assert c.get("/api/mode").json() == {"mode": "real"}
    assert c.get("/api/me").status_code == 401
    assert c.get("/api/clients").status_code == 401
    assert c.get(ws(1, "cases")).status_code == 401


def test_sign_in_out(tmp_path):
    app = real(tmp_path)
    signed_up(app).post("/api/auth/signout")
    c = TestClient(app)
    assert c.post("/api/auth/signin", json={"email": "a@ca.in", "password": "wrong-pass"}).status_code == 400
    assert c.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"}).status_code == 200
    assert c.get("/api/me").json()["email"] == "a@ca.in"
    c.post("/api/auth/signout")
    assert c.get("/api/me").status_code == 401


def test_too_many_wrong_passwords_are_refused(tmp_path):
    app = real(tmp_path)
    signed_up(app)
    c = TestClient(app)
    for _ in range(5):
        c.post("/api/auth/signin", json={"email": "a@ca.in", "password": "wrong-pass"})
    r = c.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"})
    assert r.status_code == 400 and "Too many" in r.json()["detail"]


def test_a_ca_sees_only_their_own_clients(tmp_path):
    app = real(tmp_path)
    a, b = signed_up(app, "a@ca.in"), signed_up(app, "b@ca.in")
    mine = a.post("/api/clients/sample").json()["id"]
    assert [x["id"] for x in a.get("/api/clients").json()] == [mine]
    assert b.get("/api/clients").json() == []
    assert b.get(ws(mine, "cases")).status_code == 404               # B can't read A's client...
    assert b.post(ws(mine, f"cases/{W1}/approve"), json={"approve": True, "sha256": "x"}).status_code == 404  # ...or act
    assert a.get(ws(mine, "cases")).status_code == 200


def test_clients_have_separate_cases(tmp_path):
    a = signed_up(real(tmp_path))
    one, two = (a.post("/api/clients/sample").json()["id"] for _ in range(2))
    w = a.get(ws(one, f"cases/{W1}")).json()["waiting"]
    a.post(ws(one, f"cases/{W1}/approve"), json={"approve": True, "sha256": w["sha256"]})
    assert a.get(ws(one, f"cases/{W1}")).json()["waiting"]["type"] == "reply"
    assert a.get(ws(two, f"cases/{W1}")).json()["waiting"]["type"] == "approval"  # untouched


def test_accounts_clients_and_cases_survive_a_restart(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients/sample").json()["id"]
    w = a.get(ws(cid, f"cases/{W1}")).json()["waiting"]
    a.post(ws(cid, f"cases/{W1}/approve"), json={"approve": True, "sha256": w["sha256"]})

    b = TestClient(real(tmp_path))  # a fresh server over the same folder
    assert b.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"}).status_code == 200
    assert [x["id"] for x in b.get("/api/clients").json()] == [cid]
    assert b.get(ws(cid, f"cases/{W1}")).json()["waiting"]["type"] == "reply"


def test_demo_only_actions_are_refused_in_real_mode(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients/sample").json()["id"]
    assert a.get(ws(cid, "cases")).json()["mode"] == "real"
    assert a.post(ws(cid, "reset")).status_code == 403
    assert a.get(ws(cid, f"cases/{W1}/guard-test")).status_code == 403
    assert a.post(ws(cid, "cases/W2:B029/day"), json={"run": 1}).status_code == 403


def test_the_demo_still_opens_without_sign_in():
    c = TestClient(make_app())
    assert c.get("/api/mode").json() == {"mode": "demo"}
    assert c.get("/api/cases").status_code == 200


# --- Phase 2: a real client from uploaded files -----------------------------------------------------------------
from pathlib import Path  # noqa: E402

from gstagent import data  # noqa: E402

REGISTER = (Path(__file__).parent / "fixtures" / "uploads" / "purchase_register.csv").read_bytes()
NEW = {"trade_name": "Kaveri Textiles", "gstin": data.SAMPLE.profile.gstin, "period": "102026", "language": "hi-IN",
       "receiver": "Ravi (store keeper)", "scheme": "regular_monthly"}


def test_adding_a_client_checks_the_details(tmp_path):
    a = signed_up(real(tmp_path))
    for field, value in (("gstin", "29KEMPR1791C1ZX"), ("period", "132026"), ("language", "xx-IN"),
                         ("trade_name", " "), ("receiver", "")):
        assert a.post("/api/clients", json={**NEW, field: value}).status_code == 400, field
    c = a.post("/api/clients", json=NEW).json()
    assert c["kind"] == "client" and not c["ready"] and c["files"] == {"gstr2b": False, "books": False}


def test_a_client_opens_cases_from_its_uploaded_files(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    assert a.get(ws(cid, "cases")).status_code == 409                     # nothing to check yet
    assert a.put(f"/api/clients/{cid}/gstr2b", content=b"not json").status_code == 422
    assert a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes()).status_code == 200
    r = a.put(f"/api/clients/{cid}/books", content=REGISTER)
    assert r.status_code == 200 and r.json()["bills"] == 39 and r.json()["ready"]
    got = a.get(ws(cid, "cases")).json()
    assert got["mode"] == "real"
    assert {c["case_id"] for c in got["cases"]} == {"W1:29CHCFC7955B1Z0|CP/7781", "W2:B029", "W2:B030", "W2:B031",
                                                     "W2:B032"}                # the sample's 5, no demo-only W3
    w1 = a.get(ws(cid, "cases/" + "W1:29CHCFC7955B1Z0|CP/7781")).json()
    assert w1["facts"]["to"] == "Ravi (store keeper)" and w1["facts"]["lang"] == "hi-IN"
    assert "Kaveri Textiles" in a.get(ws(cid, "cases/W2:B029")).json()["waiting"]["text"]  # the client's own name


def test_uploading_again_starts_the_cases_over(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{cid}/books", content=REGISTER)
    w = a.get(ws(cid, f"cases/{W1}")).json()["waiting"]
    a.post(ws(cid, f"cases/{W1}/approve"), json={"approve": True, "sha256": w["sha256"]})
    a.put(f"/api/clients/{cid}/books", content=REGISTER)
    assert a.get(ws(cid, f"cases/{W1}")).json()["waiting"]["type"] == "approval"


def test_only_the_owner_uploads_and_the_sample_stays_fixed(tmp_path):
    app = real(tmp_path)
    a, b = signed_up(app, "a@ca.in"), signed_up(app, "b@ca.in")
    cid = a.post("/api/clients", json=NEW).json()["id"]
    assert b.put(f"/api/clients/{cid}/books", content=REGISTER).status_code == 404
    sample = a.post("/api/clients/sample").json()["id"]
    assert a.put(f"/api/clients/{sample}/books", content=REGISTER).status_code == 409
