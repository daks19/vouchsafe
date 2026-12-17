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
    assert c.get("/api/mode").json() ["mode"] == "real"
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
def bid(invoice_no: str) -> str:
    """The id a register row gets (data.bill_id): the same on every upload."""
    import csv
    import io
    rows = list(csv.DictReader(io.StringIO(REGISTER.decode("utf-8-sig"))))
    i = next(i for i, r in enumerate(rows) if r["invoice_no"] == invoice_no)
    return data.bill_id(rows[i], rows[:i])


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
    # no demo-only W3; the three bills of suppliers who reported nothing this month wait (they may file quarterly)
    assert {c["case_id"] for c in got["cases"]} == {W1, f"W2:{bid('TSW/1489')}"}
    assert {n["invoice_no"] for n in got["not_chased"]} == {"BE/6074", "BE/5633", "UL/131"}
    assert "13-01-2027" in got["not_chased"][0]["why"]
    w1 = a.get(ws(cid, "cases/" + "W1:29CHCFC7955B1Z0|CP/7781")).json()
    assert w1["facts"]["to"] == "Ravi (store keeper)" and w1["facts"]["lang"] == "hi-IN"
    assert "Kaveri Textiles" in a.get(ws(cid, f"cases/W2:{bid('TSW/1489')}")).json()["waiting"]["text"]  # own name


def test_tally_download_uses_the_clients_uploaded_books(tmp_path):
    from xml.etree import ElementTree

    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    assert a.get(ws(cid, "tally.xml")).status_code == 409
    assert a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes()).status_code == 200
    assert a.put(f"/api/clients/{cid}/books", content=REGISTER).status_code == 200
    response = a.get(ws(cid, "tally.xml"))
    assert response.status_code == 200
    root = ElementTree.fromstring(response.content)
    assert root.findtext(".//SVCURRENTCOMPANY") == NEW["trade_name"]
    summary = a.get(ws(cid, "tally")).json()
    assert len(root.findall(".//VOUCHER")) == summary["vouchers"] == 38
    skipped, = summary["skipped"]
    assert skipped["reason"] == "Credit note is not exported."


def monthly(register: bytes, gstins=("29BTGPB9133V1ZT", "29XOJFU2199D1ZD")) -> bytes:
    """The register with a supplier_filing column: these suppliers file monthly."""
    head, *rows = register.decode().strip().splitlines()
    out = [head + ",supplier_filing"] + [r + "," + ("monthly" if r.split(",")[0] in gstins else "") for r in rows]
    return ("\n".join(out) + "\n").encode()


def test_a_monthly_supplier_is_chased_and_a_bill_of_another_month_is_not(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    july = b"29BTGPB9133V1ZT,Bharath Electricals,BE/0101,15-07-2026,10000,18,0,900,900,INV,monthly\n"
    assert a.put(f"/api/clients/{cid}/books", content=monthly(REGISTER) + july).status_code == 200
    got = a.get(ws(cid, "cases")).json()
    assert {c["case_id"] for c in got["cases"]} == {W1, *(f"W2:{bid(i)}" for i in ("BE/6074", "BE/5633", "UL/131",
                                                                                     "TSW/1489"))}
    assert [n["why"][:30] for n in got["not_chased"]] == ["Dated 15-07-2026, before 10-20"]
    weekly = monthly(REGISTER).replace(b",monthly\n", b",weekly\n", 1)
    assert a.put(f"/api/clients/{cid}/books", content=weekly).status_code == 422


def test_uploading_again_keeps_each_cases_history(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{cid}/books", content=REGISTER)
    w = a.get(ws(cid, f"cases/{W1}")).json()["waiting"]
    a.post(ws(cid, f"cases/{W1}/approve"), json={"approve": True, "sha256": w["sha256"]})
    head, *rows = REGISTER.decode().strip().splitlines()
    tsw = next(r for r in rows if "TSW/1489" in r)
    fixed = "\n".join([head, *reversed([r for r in rows if r != tsw])]) + "\n"   # rows moved, one bill gone
    assert a.put(f"/api/clients/{cid}/books", content=fixed.encode()).status_code == 200
    assert a.get(ws(cid, f"cases/{W1}")).json()["waiting"]["type"] == "reply"      # still asked, not asked again
    gone = a.get(ws(cid, f"cases/W2:{bid('TSW/1489')}")).json()
    assert gone["status"] == "resolved" and gone["waiting"] is None and "No longer a mismatch" in gone["outcome"]
    a.put(f"/api/clients/{cid}/books", content=REGISTER)                          # back again: open, not settled
    assert a.get(ws(cid, f"cases/W2:{bid('TSW/1489')}")).json()["status"] == "waiting_approval"


def test_a_later_gstr2b_closes_a_case_the_supplier_reported_late(tmp_path):
    import json as _json
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{cid}/books", content=monthly(REGISTER))
    case = f"W2:{bid('UL/131')}"
    w = a.get(ws(cid, f"cases/{case}")).json()["waiting"]
    a.post(ws(cid, f"cases/{case}/approve"), json={"approve": True, "sha256": w["sha256"]})
    run_id = a.get(ws(cid, "cases")).json()["run"]
    v = a.post(ws(cid, f"cases/{case}/check"), json={"run": run_id}).json()           # Check again: still missing
    assert v["waiting"]["type"] == "event" and v["timeline"][-1]["summary"] == "check 1: missing_in_2b"
    nov = _json.loads(data.SAMPLE.gstr2b_file().read_text())
    nov["data"]["rtnprd"] = "112026"
    ul = next(r for r in data.load_books() if r.invoice_no == "UL/131")
    nov["data"]["docdata"]["b2b"] = [{"ctin": "29XOJFU2199D1ZD", "trdnm": "Udupi Logistics", "supfildt": "10-12-2026",
                                     "supprd": "112026", "inv": [{
        "inum": "UL/131", "typ": "R", "dt": ul.invoice_date.strftime("%d-%m-%Y"), "val": str(ul.taxable_value + ul.tax),
        "pos": "29", "rev": "N", "itcavl": "Y", "rsn": "", "txval": str(ul.taxable_value), "igst": str(ul.igst),
        "cgst": str(ul.cgst), "sgst": str(ul.sgst), "cess": "0"}]}]
    nov["data"]["docdata"].pop("cdnr", None)
    r = a.put(f"/api/clients/{cid}/gstr2b", content=_json.dumps(nov).encode())
    assert r.status_code == 200 and r.json()["later"] == "112026"
    v = a.get(ws(cid, f"cases/{case}")).json()
    assert v["status"] == "resolved" and "GSTR-2B for 11-2026" in v["outcome"]
    assert a.get(ws(cid, f"cases/{W1}")).json()["status"] == "waiting_approval"     # the month's own cases stay
    sep = _json.loads(data.SAMPLE.gstr2b_file().read_text())
    sep["data"]["rtnprd"] = "092026"
    assert a.put(f"/api/clients/{cid}/gstr2b", content=_json.dumps(sep).encode()).status_code == 422


def test_only_the_owner_uploads_and_the_sample_stays_fixed(tmp_path):
    app = real(tmp_path)
    a, b = signed_up(app, "a@ca.in"), signed_up(app, "b@ca.in")
    cid = a.post("/api/clients", json=NEW).json()["id"]
    assert b.put(f"/api/clients/{cid}/books", content=REGISTER).status_code == 404
    sample = a.post("/api/clients/sample").json()["id"]
    assert a.put(f"/api/clients/{sample}/books", content=REGISTER).status_code == 409


# --- Phase 3: real messaging over Telegram (a fake bot: tests never touch the network) --------------------------
from gstagent.agent import demo as agent_demo  # noqa: E402
from gstagent.channels import telegram  # noqa: E402


class FakeTelegram:
    TelegramError = telegram.TelegramError

    def __init__(self):
        self.out, self.n = [], 100

    def bot_username(self):
        return "vouchsafe_test_bot"

    def send_text(self, text, chat_id=None):
        self.n += 1
        self.out.append((chat_id, text, self.n))
        return self.n

    def send_voice(self, ogg, chat_id=None):
        self.n += 1
        return self.n

    def send_buttons(self, text, buttons, chat_id=None):
        self.n += 1
        self.out.append((chat_id, text, self.n))
        self.buttons = buttons
        return self.n

    def answer_button(self, callback_id, text):
        self.answered = text

    def poll(self, *a, **k):
        pass


@pytest.fixture
def bot(tmp_path, monkeypatch):
    monkeypatch.setattr("gstagent.channels.voice.speak", lambda text, lang: b"ogg")
    tg = FakeTelegram()
    app = make_real_app(tmp_path, functools.partial(make_app, classify=agent_demo.offline_classify,
                                                    translate=agent_demo.offline_translate), channel="telegram", tg=tg)
    return app, tg


def text(chat, words, reply_to=None):
    return {"from": chat, "id": "1", "type": "text", "text": words, **({"reply_to": reply_to} if reply_to else {})}


def link(app, ca, cid, person, chat):
    url = next(p["link"] for p in ca.get(f"/api/clients/{cid}/people").json()["people"] if p["person"] == person)
    assert url.startswith("https://t.me/vouchsafe_test_bot?start=")
    app.on_message(text(chat, "/start " + url.split("start=")[1]))


def approve(ca, cid, case):
    w = ca.get(ws(cid, f"cases/{case}")).json()["waiting"]
    return ca.post(ws(cid, f"cases/{case}/approve"), json={"approve": True, "sha256": w["sha256"]})


def test_each_person_gets_a_link_and_using_it_links_their_chat(bot):
    app, tg = bot
    a = signed_up(app)
    cid = a.post("/api/clients/sample").json()["id"]
    got = a.get(f"/api/clients/{cid}/people").json()
    assert got["telegram"] and {p["person"] for p in got["people"]} >= {"receiver", "owner", "cafe", "supplier:29BTGPB9133V1ZT"}
    link(app, a, cid, "receiver", "555")
    assert "Linked to Sri Lakshmi Agro Traders (sample)" in tg.out[-1][1] and tg.out[-1][0] == "555"
    people = {p["person"]: p for p in a.get(f"/api/clients/{cid}/people").json()["people"]}
    assert people["receiver"]["linked"] and people["receiver"]["link"] is None
    app.on_message(text("777", "/start not-a-real-token"))
    assert "isn't valid" in tg.out[-1][1]


def test_nothing_goes_out_until_the_person_is_linked_and_then_only_to_them(bot):
    app, tg = bot
    a = signed_up(app)
    cid = a.post("/api/clients/sample").json()["id"]
    r = approve(a, cid, W1)
    assert r.status_code == 502 and "hasn't linked Telegram yet" in r.json()["detail"]
    assert tg.out == []
    link(app, a, cid, "receiver", "555")
    assert a.post(ws(cid, f"cases/{W1}/retry")).status_code == 200
    sent = [o for o in tg.out if "CP/7781" in o[1]]
    assert sent and {o[0] for o in sent} == {"555"}            # only the linked chat; never the demo chat (None)
    assert a.get(ws(cid, f"cases/{W1}")).json()["waiting"]["type"] == "reply"


def test_the_reply_comes_back_to_the_right_case(bot):
    app, tg = bot
    a = signed_up(app)
    cid = a.post("/api/clients/sample").json()["id"]
    link(app, a, cid, "receiver", "555")
    approve(a, cid, W1)
    app.on_message(text("555", "never ordered"))
    v = a.get(ws(cid, f"cases/{W1}")).json()
    assert any(e["kind"] == "shop.replied" and e["summary"] == "never ordered" for e in v["timeline"])
    assert v["waiting"]["type"] == "approval"                    # the hand-off to the CA, for the owner to approve


def test_two_questions_waiting_needs_a_swipe_reply(bot):
    app, tg = bot
    a = signed_up(app)
    one, two = (a.post("/api/clients/sample").json()["id"] for _ in range(2))
    for cid in (one, two):
        link(app, a, cid, "receiver", "555")
        approve(a, cid, W1)
    app.on_message(text("555", "never ordered"))
    assert "Swipe the one you are answering" in tg.out[-1][1]
    asked_two = [o for o in tg.out if "CP/7781" in o[1]][-1][2]  # the second client's question came last
    app.on_message(text("555", "never ordered", reply_to=asked_two))
    assert a.get(ws(two, f"cases/{W1}")).json()["waiting"]["type"] == "approval"   # the swiped one moved
    assert a.get(ws(one, f"cases/{W1}")).json()["waiting"]["type"] == "reply"      # the other still waits


def test_strangers_are_told_and_suppliers_writing_back_reach_the_ca(bot):
    app, tg = bot
    a = signed_up(app)
    cid = a.post("/api/clients/sample").json()["id"]
    app.on_message(text("999", "hello"))
    assert "isn't linked" in tg.out[-1][1]
    link(app, a, cid, "supplier:29BTGPB9133V1ZT", "888")
    app.on_message(text("888", "We will file GSTR-1A this week"))
    assert "with the accountant" in tg.out[-1][1]
    notes = [e for e in a.get(ws(cid, "cases/W2:B029")).json()["timeline"] if e["kind"] == "supplier.replied"]
    assert notes and "We will file GSTR-1A this week" in notes[0]["summary"]


def test_real_clients_need_a_paid_ai_key_but_the_sample_does_not(tmp_path):
    free = make_real_app(tmp_path, functools.partial(make_app), ai=True, paid=False)
    a = signed_up(free)
    real_client = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{real_client}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{real_client}/books", content=REGISTER)
    r = a.get(ws(real_client, "cases"))
    assert r.status_code == 403 and "paid AI key" in r.json()["detail"]
    sample = a.post("/api/clients/sample").json()["id"]
    assert a.get(ws(sample, "cases")).status_code == 200            # fictional data: any tier is fine
    paid = TestClient(make_real_app(tmp_path, functools.partial(make_app), ai=True, paid=True))
    assert paid.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"}).status_code == 200
    assert paid.get(ws(real_client, "cases")).status_code == 200


def test_no_page_sends_a_real_clients_text_to_a_free_ai_tier(tmp_path):
    calls = []
    free = make_real_app(tmp_path, functools.partial(make_app, translate=lambda t, lang: calls.append(t) or t),
                         ai=True, paid=False)
    a = signed_up(free)
    cid = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{cid}/books", content=REGISTER)
    assert a.get(f"/api/clients/{cid}/people").status_code == 200   # the page still opens, without supplier rows
    assert a.get(ws(cid, "cases")).status_code == 403
    assert calls == []                                               # nothing was translated


def test_sign_up_can_be_limited_to_invited_cas(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNUP_CODES", "ca-pilot-1, ca-pilot-2")
    c = TestClient(real(tmp_path))
    assert c.get("/api/mode").json()["signup_code"] is True
    body = {"email": "a@ca.in", "name": "CA", "password": "longpass1"}
    assert c.post("/api/auth/signup", json=body).status_code == 400
    assert c.post("/api/auth/signup", json={**body, "code": "wrong"}).status_code == 400
    assert c.post("/api/auth/signup", json={**body, "code": "ca-pilot-2"}).status_code == 200


def test_links_expire_and_a_linked_person_can_be_unlinked(bot, monkeypatch):
    import gstagent.accounts as accounts
    app, tg = bot
    a = signed_up(app)
    cid = a.post("/api/clients/sample").json()["id"]
    store = app.store
    old = store.invite(cid, "owner", "Owner")
    now = accounts.time.time()
    monkeypatch.setattr(accounts.time, "time", lambda: now + 49 * 3600)   # two days later
    assert store.link(old, "chat-1") is None                              # the old link no longer works
    fresh = store.invite(cid, "owner", "Owner")
    assert fresh != old and store.link(fresh, "chat-1")["person"] == "owner"
    assert store.chat_for(cid, "owner") == "chat-1"
    assert a.delete(f"/api/clients/{cid}/people/owner").status_code == 200
    assert store.chat_for(cid, "owner") is None


def test_a_real_approval_names_the_signed_in_ca_and_a_browser_cant_pretend(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients/sample").json()["id"]
    w = a.get(ws(cid, f"cases/{W1}")).json()["waiting"]
    a.post(ws(cid, f"cases/{W1}/approve"), json={"approve": True, "sha256": w["sha256"]},
           headers={"x-vouchsafe-user": "The Owner"})
    said = a.get(ws(cid, f"cases/{W1}")).json()["timeline"][1]["summary"]
    assert "by CA (a@ca.in) on the dashboard" in said and "The Owner" not in said


def test_the_proof_page_needs_no_sign_in(tmp_path):
    assert TestClient(real(tmp_path)).get("/api/proof").status_code == 200


def tap(chat, data):
    return {"from": chat, "id": "9", "type": "button", "data": data, "callback_id": "cb1"}


def test_the_owner_approves_on_their_own_phone(bot):
    app, tg = bot
    a = signed_up(app)
    cid = a.post("/api/clients/sample").json()["id"]
    assert a.post(ws(cid, f"cases/{W1}/ask-owner")).status_code == 502          # owner not linked yet
    link(app, a, cid, "owner", "owner-chat")
    link(app, a, cid, "receiver", "staff-chat")
    r = a.post(ws(cid, f"cases/{W1}/ask-owner"))
    assert r.status_code == 200 and tg.out[-1][0] == "owner-chat" and "Send it?" in tg.out[-1][1]
    yes = next(d for label, d in tg.buttons if d.endswith(":y"))
    app.on_message(tap("staff-chat", yes))                                       # someone else's tap: ignored
    assert tg.answered == "This button isn't for this chat."
    assert a.get(ws(cid, f"cases/{W1}")).json()["waiting"]["type"] == "approval"
    app.on_message(tap("owner-chat", yes))
    v = a.get(ws(cid, f"cases/{W1}")).json()
    assert tg.answered == "Sent." and v["waiting"]["type"] == "reply"
    assert any("by the owner on their phone" in e["summary"] for e in v["timeline"])
    app.on_message(tap("owner-chat", yes))                                       # a second tap does nothing
    assert "already decided" in tg.answered


def test_a_tap_on_an_old_draft_does_nothing(bot):
    app, tg = bot
    a = signed_up(app)
    cid = a.post("/api/clients/sample").json()["id"]
    link(app, a, cid, "owner", "owner-chat")
    a.post(ws(cid, f"cases/{W1}/ask-owner"))
    yes = next(d for label, d in tg.buttons if d.endswith(":y"))
    approve(a, cid, W1)                                                          # the CA approved it meanwhile
    app.on_message(tap("owner-chat", yes))
    assert "already decided" in tg.answered


# --- Real-mode month dry run (8 Dec): what a restart or a second look used to lose ---------------------------------
PHOTOS = Path(__file__).parent / "fixtures" / "bills"


def real_client_files(a, cid: int) -> int:
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{cid}/books", content=REGISTER)
    return cid


def real_client(a) -> int:
    return real_client_files(a, a.post("/api/clients", json=NEW).json()["id"])


def photo(a, cid: int, name: str) -> dict:
    return a.post(ws(cid, "bills"), content=(PHOTOS / f"{name}.png").read_bytes(),
                  headers={"content-type": "image/png"}).json()


def test_bill_photos_case_notes_and_the_owners_yes_survive_a_restart(tmp_path):
    a = signed_up(real(tmp_path))
    cid = real_client(a)
    assert photo(a, cid, "nandi_missing_in_2b")["case_id"] == "W2:IMG001"  # a bill only the photo knows about
    assert approve(a, cid, "W2:IMG001").json()["waiting"]["type"] == "event"         # already asked the supplier
    assert photo(a, cid, "chamundi_matches_2b")["matched_case"] == W1        # its history says the bill came
    rb = a.get(ws(cid, "readback")).json()
    a.post(ws(cid, "readback/confirm"), json={"sha256": rb["sha256"]})
    before = a.get(ws(cid, f"cases/{W1}/history")).json()["fingerprint"]

    b = TestClient(real(tmp_path))  # a fresh server over the same folder
    b.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"})
    assert {"W2:IMG001", W1} <= {c["case_id"] for c in b.get(ws(cid, "cases")).json()["cases"]}
    assert b.get(ws(cid, "cases/W2:IMG001")).json()["waiting"]["type"] == "event"
    assert b.get(ws(cid, f"cases/{W1}/history")).json()["fingerprint"] == before  # nothing dropped from history
    again = b.get(ws(cid, "readback")).json()
    assert again["sha256"] == rb["sha256"] and again["confirmed"] and "a@ca.in" in again["confirmed_by"]
    again = photo(b, cid, "nandi_missing_in_2b")  # sent twice: still known after the restart, so no second case
    assert again["bill_id"] == "IMG003" and again["case_id"] is None


def test_a_bill_photo_and_its_review_survive_a_restart_and_stay_with_their_client(tmp_path):
    a = signed_up(real(tmp_path))
    cid, other = real_client(a), real_client(a)
    sent = (PHOTOS / "nandi_missing_in_2b.png").read_bytes()
    assert photo(a, cid, "nandi_missing_in_2b")["photo_id"] == "IMG001"
    b = TestClient(real(tmp_path))  # a fresh server over the same folder
    b.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"})
    r = b.get(ws(cid, "bills/IMG001")).json()
    assert r["case_id"] == "W2:IMG001" and r["gstin"]["valid"] and r["match"]["status"] == "missing_in_2b"
    assert b.get(ws(cid, "bills/IMG001/photo")).content == sent
    assert b.get(ws(cid, "bills")).json()["bills"][0]["photo_id"] == "IMG001"
    assert b.get(ws(other, "bills/IMG001/photo")).status_code == 404  # another client's inbox has no such bill


def test_a_supplier_page_shows_only_that_clients_cases(tmp_path):
    a = signed_up(real(tmp_path))
    sample = a.post("/api/clients/sample").json()["id"]
    other = real_client(a)
    top = a.get(ws(sample, "suppliers")).json()["suppliers"][0]["supplier"]
    p = a.get(ws(sample, f"suppliers/{top}")).json()
    assert p["open_cases"] and all(c["case_id"] in {b["case_id"] for b in p["bills"]} for c in p["open_cases"])
    theirs = a.get(ws(other, f"suppliers/{top}"))
    assert theirs.status_code == 404 or not set(c["case_id"] for c in theirs.json()["open_cases"]) - {
        b["case_id"] for b in theirs.json()["bills"]}


def test_a_reply_typed_on_the_dashboard_names_who_typed_it(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients/sample").json()["id"]
    approve(a, cid, W1)
    a.post(ws(cid, f"cases/{W1}/reply"), json={"run": 1, "text": "never ordered"})
    kinds = {e["kind"]: e["summary"] for e in a.get(ws(cid, f"cases/{W1}")).json()["timeline"]}
    assert kinds["shop.replied"] == "never ordered" and "CA (a@ca.in)" in kinds["reply.typed"]


def test_a_rejected_invoice_is_never_counted_even_if_its_bill_turns_up(tmp_path):
    a = signed_up(real(tmp_path))
    cid = real_client(a)
    approve(a, cid, W1)
    a.post(ws(cid, f"cases/{W1}/reply"), json={"run": 1, "text": "never ordered"})
    approve(a, cid, W1)  # hand-off to the CA
    w = a.get(ws(cid, f"cases/{W1}")).json()["waiting"]
    assert a.post(ws(cid, f"cases/{W1}/decide"), json={"choice": "reject", "sha256": w["sha256"]}).status_code == 200
    counted = a.get(ws(cid, "readback")).json()["text"].splitlines()[1]
    photo(a, cid, "chamundi_matches_2b")  # the bill for CP/7781 arrives after the CA rejected it
    text = a.get(ws(cid, "readback")).json()["text"]
    assert text.splitlines()[1] == counted  # same bills, same GST
    assert "Chamundi Packaging invoice CP/7781, ₹73,160: Not claimed; your CA rejected it in IMS." in text


def test_the_portfolio_names_each_client_as_the_ca_does_and_counts_days_from_today(tmp_path):
    from datetime import date
    a = signed_up(real(tmp_path))
    real_client(a)
    a.post("/api/clients/sample")
    p = a.get("/api/portfolio").json()
    assert sorted(r["name"] for r in p["clients"]) == ["Kaveri Textiles", "Sri Lakshmi Agro Traders (sample)"]
    for r in p["clients"]:
        assert r["days_left"] == (date.fromisoformat(r["gstr3b_due"]) - date.fromisoformat(p["today"])).days


def test_a_ca_reports_a_cancelled_supplier_and_a_w3_case_keeps_that_clients_bills(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    tumkur = {"gstin": "29VFDCT4078L1ZW", "effective_from": "2026-10-01"}
    assert a.post(f"/api/clients/{cid}/cancelled", json=tumkur).status_code == 400  # no files yet
    real_client_files(a, cid)
    for bad in ({**tumkur, "gstin": "29VFDCT4078L1ZX"}, {**tumkur, "gstin": NEW["gstin"]},
                {**tumkur, "effective_from": "2999-01-01"}):
        assert a.post(f"/api/clients/{cid}/cancelled", json=bad).status_code == 400, bad
    assert signed_up(a.app, "b@ca.in").post(f"/api/clients/{cid}/cancelled", json=tumkur).status_code == 404
    sample = a.post("/api/clients/sample").json()["id"]
    assert a.post(f"/api/clients/{sample}/cancelled", json=tumkur).status_code == 409

    got = a.post(f"/api/clients/{cid}/cancelled", json=tumkur).json()
    assert got["cancelled"] == [tumkur]
    assert a.post(f"/api/clients/{cid}/cancelled", json=tumkur).status_code == 400  # reported once only
    case = a.get(ws(cid, "cases/W3:29VFDCT4078L1ZW")).json()
    text = case["waiting"]["text"]
    assert "2 bills dated on or after that are exposed" in text and "TSW/517" in text and "TSW/1489" in text
    assert "Chamundi" not in text  # the client's own bills, never the sample's
    said = {e["kind"]: e["summary"] for e in case["timeline"]}
    assert "CA (a@ca.in)" in said["ca.reported"] and "01-10-2026" in said["ca.reported"]

    b = TestClient(real(tmp_path))  # still there after a restart
    b.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"})
    assert b.get(ws(cid, "cases/W3:29VFDCT4078L1ZW")).json()["waiting"]["action"] == "ca_handoff"


@pytest.mark.parametrize("section", ["b2b", "b2ba"])
def test_an_amount_the_supplier_corrects_closes_the_case_from_a_later_gstr2b(tmp_path, section):
    import json as _json
    a = signed_up(real(tmp_path))
    cid = real_client(a)
    case = f"W2:{bid('TSW/1489')}"  # the supplier filed taxable ₹45,000; the bill says ₹54,000
    w = a.get(ws(cid, f"cases/{case}")).json()["waiting"]
    a.post(ws(cid, f"cases/{case}/approve"), json={"approve": True, "sha256": w["sha256"]})
    fixed = {"inum": "TSW/1489", "typ": "R", "dt": "26-10-2026", "val": "63720.00", "pos": "29", "rev": "N",
             "itcavl": "Y", "rsn": "", "txval": "54000", "igst": "0", "cgst": "4860.00", "sgst": "4860.00", "cess": "0"}
    if section == "b2ba":  # an amendment row names the invoice it corrects
        fixed = {**fixed, "oinum": "TSW/1489", "oidt": "26-10-2026"}
    dec = _json.loads(data.SAMPLE.gstr2b_file().read_text())
    dec["data"]["rtnprd"] = "122026"
    dec["data"]["docdata"] = {section: [{"ctin": "29VFDCT4078L1ZW", "trdnm": "Tumkur Steel Works",
                                         "supfildt": "20-12-2026", "supprd": "102026", "inv": [fixed]}]}
    r = a.put(f"/api/clients/{cid}/gstr2b", content=_json.dumps(dec).encode())
    assert r.status_code == 200 and r.json()["later"] == "122026"
    v = a.get(ws(cid, f"cases/{case}")).json()
    assert v["status"] == "resolved" and v["outcome"].startswith("Supplier fixed it") and "12-2026" in v["outcome"]
    assert "Tumkur Steel Works invoice TSW/1489: GST ₹9,720. The supplier corrected it" in \
        a.get(ws(cid, "readback")).json()["text"]


def test_the_read_back_tells_the_owner_about_bills_nobody_is_chasing_yet(tmp_path):
    a = signed_up(real(tmp_path))
    cid = real_client(a)
    assert len(a.get(ws(cid, "cases")).json()["not_chased"]) == 3  # BE/6074, BE/5633, UL/131: not late yet
    text = a.get(ws(cid, "readback")).json()["text"]
    assert "- 3 other bills, GST ₹9,810: their suppliers haven't reported them for this month" in text


def test_an_amount_case_in_the_ims_list_shows_the_value_the_supplier_filed(tmp_path):
    a = signed_up(real(tmp_path))
    cid = real_client(a)
    case = f"W2:{bid('TSW/1489')}"
    approve(a, cid, case)
    run_id = a.get(ws(cid, "cases")).json()["run"]
    for _ in range(3):  # three portal checks, then the hand-off to the CA
        a.post(ws(cid, f"cases/{case}/check"), json={"run": run_id})
    approve(a, cid, case)
    w = a.get(ws(cid, f"cases/{case}")).json()["waiting"]
    assert a.post(ws(cid, f"cases/{case}/decide"), json={"choice": "pending", "sha256": w["sha256"]}).status_code == 200
    row = a.get(ws(cid, "ims-list")).json()["rows"][0]
    assert (row["invoice_no"], row["action"], row["value"]) == ("TSW/1489", "Pending", "₹53,100")  # as in GSTR-2B


def test_a_real_clients_bill_inbox_has_no_demo_samples(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{cid}/books", content=REGISTER)
    got = a.get(ws(cid, "bills")).json()
    assert got["bills"] == [] and not got.get("samples")
    assert a.get(ws(cid, "bills/samples/chamundi_matches_2b")).status_code == 404


def test_a_real_clients_notice_page_has_no_demo_sample(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{cid}/books", content=REGISTER)
    assert a.get(ws(cid, "notices")).json() == {"notices": [], "samples": []}
    assert a.get(ws(cid, "notices/samples/drc01c_sample")).status_code == 404


def test_a_real_clients_impact_says_it_is_real(tmp_path):
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    a.put(f"/api/clients/{cid}/gstr2b", content=data.SAMPLE.gstr2b_file().read_bytes())
    a.put(f"/api/clients/{cid}/books", content=REGISTER)
    got = a.get(ws(cid, "impact")).json()
    assert got["real"] and "real files" in got["source"] and got["rows"][0]["n"] == 39


# --- Review of the dry-run fixes -----------------------------------------------------------------------------------
def test_a_photo_bill_added_to_the_register_keeps_one_case(tmp_path):
    a = signed_up(real(tmp_path))
    cid = real_client(a)
    old = photo(a, cid, "nandi_missing_in_2b")["case_id"]
    approve(a, cid, old)  # the supplier has been asked
    f = a.get(ws(cid, f"cases/{old}")).json()["facts"]
    half = float(f["tax"]) / 2
    day = "-".join(reversed(f["invoice_date"].split("-")))
    row = f'{f["ctin"]},{f["supplier"]},{f["invoice_no"]},{day},{f["taxable"]},18,0,{half},{half}'
    register = REGISTER if isinstance(REGISTER, bytes) else REGISTER.encode()
    for _ in range(2):  # and again on the next upload
        assert a.put(f"/api/clients/{cid}/books", content=register.rstrip() + f"\n{row}\n".encode()).status_code == 200
        w2 = [c["case_id"] for c in a.get(ws(cid, "cases")).json()["cases"] if c["case_id"].startswith("W2:")]
        same = [x for x in w2 if a.get(ws(cid, f"cases/{x}")).json()["facts"]["invoice_no"] == f["invoice_no"]]
        assert same == [old]
        assert a.get(ws(cid, f"cases/{old}")).json()["waiting"]["type"] == "event"


def test_a_current_month_gstr2b_with_only_amendments_is_refused(tmp_path):
    import json as _json
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    d = _json.loads(data.SAMPLE.gstr2b_file().read_text())
    d["data"]["docdata"] = {"b2ba": d["data"]["docdata"]["b2b"][:1]}
    r = a.put(f"/api/clients/{cid}/gstr2b", content=_json.dumps(d).encode())
    assert r.status_code >= 400 and "no invoices" in r.json()["detail"]


def test_the_read_back_does_not_call_an_earlier_months_bill_unreported():
    from datetime import date
    from decimal import Decimal

    from gstagent import readback
    from gstagent.models import BookEntry

    old = BookEntry(id="B1", supplier_gstin_raw="29VFDCT4078L1ZW", supplier_name="T", invoice_no="1",
                    invoice_date=date(2026, 9, 20), taxable_value=Decimal("100"), rate=Decimal("18"),
                    cgst=Decimal("9"), sgst=Decimal("9"))
    text, _ = readback.draft("102026", [], {"B1": old}, [], [{"bill_id": "B1"}])
    assert "other bill" not in text


def test_a_typed_reply_keeps_its_author_when_the_step_fails(tmp_path, monkeypatch):
    from gstagent.llm import LLMError

    def busy(question, reply):
        raise LLMError("busy")
    monkeypatch.setattr(agent_demo, "offline_classify", busy)
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients/sample").json()["id"]
    approve(a, cid, W1)
    assert a.post(ws(cid, f"cases/{W1}/reply"), json={"run": 1, "text": "never ordered"}).status_code == 502
    kinds = [e["kind"] for e in a.get(ws(cid, f"cases/{W1}")).json()["timeline"]]
    assert "reply.typed" in kinds


def test_a_cancelled_report_needs_bills_and_a_workspace_that_can_open(tmp_path):
    a = signed_up(real(tmp_path))
    cid = real_client(a)
    late = {"gstin": "29VFDCT4078L1ZW", "effective_from": "2026-11-30"}
    r = a.post(f"/api/clients/{cid}/cancelled", json=late)
    assert r.status_code == 400 and "no bills" in r.json()["detail"]
    unpaid = TestClient(make_real_app(tmp_path, functools.partial(make_app), ai=True))
    unpaid.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"})
    r = unpaid.post(f"/api/clients/{cid}/cancelled", json={**late, "effective_from": "2026-10-01"})
    assert r.status_code == 403
    assert a.get("/api/clients").json()[0]["cancelled"] == []


def test_each_client_has_its_own_settings(tmp_path):
    a = signed_up(real(tmp_path))
    sample = a.post("/api/clients/sample").json()["id"]
    other = real_client(a)
    assert a.get(ws(sample, "settings")).json()["business"]["trade_name"] != a.get(ws(other, "settings")).json()["business"]["trade_name"]
    assert TestClient(real(tmp_path)).get(ws(sample, "settings")).status_code == 401  # signed in only


def test_a_preview_explains_a_bad_file_and_changes_nothing_until_the_ca_uploads(tmp_path):
    """Bring your books: the CA sees what a file would load first; only the upload itself replaces the month."""
    a = signed_up(real(tmp_path))
    cid = a.post("/api/clients", json=NEW).json()["id"]
    two_b = data.SAMPLE.gstr2b_file().read_bytes()
    wrong = two_b.replace(b'"rtnprd": "102026"', b'"rtnprd": "092026"').replace(b'"rtnprd":"102026"', b'"rtnprd":"092026"')
    p = a.put(f"/api/clients/{cid}/gstr2b?preview=1", content=wrong).json()
    assert not p["ok"] and "for 09-2026, not 10-2026" in p["error"] and "Nothing has changed" in p["fix"]
    p = a.put(f"/api/clients/{cid}/gstr2b?preview=1", content=two_b).json()
    assert p["ok"] and p["period"] == "102026" and p["invoices"] > 30 and not p["replaces"]
    bad = REGISTER.replace(b"TSW/1489", b"").replace(b"\n", b"\nx,y,z\n", 1)  # an empty invoice no., a short row
    p = a.put(f"/api/clients/{cid}/books?preview=1", content=bad).json()
    assert not p["ok"] and p["accepted"] >= 37 and len(p["skipped"]) == 2 and p["error"].startswith("Row 2:")
    assert a.get("/api/clients").json()[0]["files"] == {"gstr2b": False, "books": False}  # nothing written
    assert a.put(f"/api/clients/{cid}/books?preview=1", content=REGISTER).json()["ok"]
    a.put(f"/api/clients/{cid}/gstr2b", content=two_b)
    assert a.put(f"/api/clients/{cid}/books", content=REGISTER).json()["ready"]
    assert a.put(f"/api/clients/{cid}/books?preview=1", content=REGISTER).json()["replaces"] is True
    assert len(a.get(ws(cid, "cases")).json()["cases"]) == 2  # a clean file opens cases


def test_a_real_install_opens_without_the_demo_landing_painted_first():
    from pathlib import Path

    from gstagent.workspaces import without_first_paint
    page = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'id="first-paint"' in page  # the public demo draws the landing's top before any script
    plain = without_first_paint(page)
    assert 'first-paint"' not in plain and "Did this order arrive?" not in plain.split("<noscript>")[0]
    assert '<div id="root"></div>' in plain and "<noscript>" in plain and '<script type="module"' in plain


def test_supabase_checks_the_password(tmp_path, supabase):
    app = real(tmp_path)
    signed_up(app).post("/api/auth/signout")
    assert supabase.users["a@ca.in"] == "longpass1"
    c = TestClient(app)
    assert c.post("/api/auth/signin", json={"email": "a@ca.in", "password": "wrong-pass"}).status_code == 400
    assert c.post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"}).status_code == 200
    assert c.get("/api/me").json()["email"] == "a@ca.in"


def test_public_sign_up_then_invite_links_the_account(tmp_path, supabase, monkeypatch):
    monkeypatch.setenv("SIGNUP_CODES", "abc")
    app = real(tmp_path)
    supabase.users["b@ca.in"] = "longpass1"  # made on the public site
    body = {"email": "b@ca.in", "password": "longpass1"}
    r = TestClient(app).post("/api/auth/signin", json=body)
    assert r.status_code == 400 and "Your account is ready" in r.json()["detail"]
    assert TestClient(app).post("/api/auth/signup", json={**body, "name": "CA", "code": "abc"}).status_code == 200
    r = TestClient(app).post("/api/auth/signup", json={**body, "name": "CA", "code": "abc"})
    assert r.status_code == 400 and "already exists" in r.json()["detail"]


def test_supabase_down_is_503(tmp_path, supabase):
    supabase.down = True
    r = TestClient(real(tmp_path)).post("/api/auth/signin", json={"email": "a@ca.in", "password": "longpass1"})
    assert r.status_code == 503 and "isn't reachable" in r.json()["detail"]


def test_an_old_local_account_cannot_be_taken_over_by_signing_up(tmp_path, supabase):
    app = real(tmp_path)
    app.store.sign_up("old@ca.in", "Old", "oldpassword1")  # made before Supabase was set up
    r = TestClient(app).post("/api/auth/signup", json={"email": "old@ca.in", "name": "X", "password": "attacker-pw1"})
    assert r.status_code == 400 and "already exists" in r.json()["detail"]
    assert "old@ca.in" not in supabase.users


def test_an_old_local_account_signs_in_once_and_moves_to_supabase(tmp_path, supabase):
    app = real(tmp_path)
    app.store.sign_up("old@ca.in", "Old", "oldpassword1")
    c = TestClient(app)
    assert c.post("/api/auth/signin", json={"email": "old@ca.in", "password": "wrong-pass"}).status_code == 400
    assert c.post("/api/auth/signin", json={"email": "old@ca.in", "password": "oldpassword1"}).status_code == 200
    assert supabase.users["old@ca.in"] == "oldpassword1"


def test_guessing_through_create_account_is_throttled(tmp_path, supabase, monkeypatch):
    app = real(tmp_path)
    supabase.users["b@ca.in"] = "longpass1"  # made on the public site
    body = {"email": "b@ca.in", "name": "CA"}
    for _ in range(5):
        assert TestClient(app).post("/api/auth/signup", json={**body, "password": "guess-pass1"}).status_code == 400
    r = TestClient(app).post("/api/auth/signup", json={**body, "password": "longpass1"})
    assert r.status_code == 400 and "Too many tries" in r.json()["detail"]


def test_general_phone_inbox_reply_is_linked_and_isolated(bot):
    app, tg = bot
    a = signed_up(app)
    cid = a.post("/api/clients/sample").json()["id"]
    b = signed_up(app, "other@ca.in")
    other = b.post("/api/clients/sample").json()["id"]
    link(app, a, cid, "owner", "111")
    app.on_message({**text("111", "Can we review the month?"), "id": "15"})
    assert "accountant's inbox" in tg.out[-1][1]
    path = ws(cid, "conversations")
    inbox = a.get(path).json()["inbox"]
    assert len(inbox) == 1 and inbox[0]["person"] == "owner"
    assert b.get(path).status_code == 404 and b.get(ws(other, "conversations")).json()["inbox"] == []
    draft = a.post(path + "/draft", json={"person":"owner","text":"Please bring the register."}).json()
    assert a.post(path + "/send", json={"token":draft["token"]}).status_code == 200
    assert tg.out[-1][:2] == ("111", "Please bring the register.")
    assert a.get(path).json()["inbox"][0]["source"] == "Telegram text"
    assert a.post(path + "/send", json={"token":draft["token"]}).status_code == 409
