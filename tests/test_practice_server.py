"""The sample practice served: each client starts mid-month, each visitor gets their own copy."""

import json
from decimal import Decimal
import threading
import time
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from gstagent import data, practice
from gstagent.dashboard import make_app
from gstagent.mock_gstn.app import make_portal

PRACTICE = json.loads((data.DEFAULT_DIR / "practice.json").read_text())
CLIENTS = [s for s in PRACTICE if "folder" not in s]
ALLOWED = {"new": {"waiting_approval"}, "asked": {"waiting_reply", "waiting_supplier", "waiting_ca"},
           "with_ca": {"waiting_ca", "resolved"}, "resolved": {"resolved"}, "declined": {"declined"}}


def workspace(spec) -> tuple[TestClient, str]:
    shop = data.Shop(data.DEFAULT_DIR / "clients" / spec["slug"])
    lang = shop.profile.preferred_language
    return TestClient(make_app(lang=lang, shop=shop, portal_app=make_portal(shop))), lang


def statuses(ws: TestClient) -> dict[str, str]:
    return {r["case_id"]: r["status"] for r in ws.get("/api/cases").json()["cases"]}


@pytest.mark.parametrize("spec", CLIENTS, ids=lambda s: s["slug"])
def test_start_up_reaches_each_target(spec):
    ws, lang = workspace(spec)
    plan = practice.targets(spec, list(statuses(ws)))
    practice.start_up(ws, spec, lang)
    got = statuses(ws)
    assert sorted(plan) == sorted(got)
    for cid, start in plan.items():
        assert got[cid] in ALLOWED[start], f"{spec['slug']} {cid}: {start} gave {got[cid]}"


def test_will_file_supplier_files_on_day_one():
    spec = next(s for s in CLIENTS if "not_filed_will_file" in s["problems"])
    ws, lang = workspace(spec)
    ctin = data.load_json("gstr1a_event.json", data.DEFAULT_DIR / "clients" / spec["slug"])["ctin"]
    run = ws.get("/api/cases").json()["run"]
    cid = next(c for c in statuses(ws) if c.startswith("W2:") and ws.get(f"/api/cases/{c}").json()["facts"]["ctin"] == ctin)
    w = ws.get(f"/api/cases/{cid}").json()["waiting"]
    ws.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": w["sha256"]})
    ws.post(f"/api/cases/{cid}/day", json={"run": run})
    assert statuses(ws)[cid] != "waiting_supplier"


# ---- the practice app: one private practice per visitor ---------------------------------------------------------

import functools  # noqa: E402

from gstagent import workspaces  # noqa: E402
from gstagent.workspaces import make_real_app  # noqa: E402


def practice_app(var):
    return make_real_app(var, functools.partial(make_app), practice=PRACTICE)


def visitor(app) -> TestClient:
    c = TestClient(app)
    assert c.post("/api/demo/start").status_code == 200
    return c


def ids(c: TestClient) -> dict[str, int]:
    return {x["name"]: x["id"] for x in c.get("/api/clients").json()}


def case_rows(c: TestClient, client_id: int) -> dict[str, str]:
    return {r["case_id"]: r["status"] for r in c.get(f"/api/w/{client_id}/cases").json()["cases"]}


def approve_first(c: TestClient, client_id: int) -> str:
    cid = next(k for k, v in case_rows(c, client_id).items() if v == "waiting_approval")
    w = c.get(f"/api/w/{client_id}/cases/{cid}").json()["waiting"]
    assert c.post(f"/api/w/{client_id}/cases/{cid}/approve", json={"approve": True, "sha256": w["sha256"]}).status_code == 200
    return cid


def test_start_gives_a_practice_of_15(tmp_path):
    c = TestClient(practice_app(tmp_path))
    assert c.get("/api/mode").json() == {
        "mode": "real", "sample": True, "signup_code": False, "lang": None, "signup_open": False,
        "demo_login": {"email": "demo@vouchsafe.app", "password": ""}}
    assert c.get("/api/me").status_code == 401
    assert c.post("/api/demo/start").status_code == 200
    names = list(ids(c))
    assert len(names) == 15 and names[0].startswith("Sri Lakshmi") and "Kaveri Textiles" in names


def test_two_visitors_never_share_clicks(tmp_path):
    app = practice_app(tmp_path)
    a, b = visitor(app), visitor(app)
    cid = approve_first(a, ids(a)["Kaveri Textiles"])
    assert case_rows(a, ids(a)["Kaveri Textiles"])[cid] != "waiting_approval"
    assert case_rows(b, ids(b)["Kaveri Textiles"])[cid] == "waiting_approval"
    assert b.get(f"/api/w/{ids(a)['Kaveri Textiles']}/cases").status_code == 404  # not b's client


def test_every_client_opens_and_today_spans_the_practice(tmp_path):
    c = visitor(practice_app(tmp_path))
    for name, client_id in ids(c).items():
        assert case_rows(c, client_id), name
    today = c.get("/api/today").json()
    assert today["today"] == "2026-11-19"
    assert len({x["client"] for x in today["needs_you"]}) >= 3
    languages = {x["client"]: x["language"] for x in today["needs_you"]}  # the guide sends W1 to the phone-holder's language
    assert languages["Kaveri Textiles"] == "ta-IN" and languages["Sri Lakshmi Agro Traders"] == "kn-IN"
    rows = c.get("/api/portfolio").json()["clients"]
    assert len(rows) == 15 and all(r["cases"] and r["link"] for r in rows)
    # each client on a GSTR-3B date opens its own return pack, never the one on screen
    ids_by_name = ids(c)
    for d in today["deadlines"]:
        assert d["links"] == {n: f"#return-pack?client={ids_by_name[n]}" for n in d["clients"]}


def test_account_actions_refused(tmp_path):
    c = visitor(practice_app(tmp_path))
    kaveri = ids(c)["Kaveri Textiles"]
    for method, path, body in (("post", "/api/auth/signup", {"email": "a@ca.in", "name": "CA", "password": "longpass1"}),
                               ("post", "/api/auth/signin", {"email": "a@ca.in", "password": "longpass1"}),
                               ("post", "/api/clients", {"trade_name": "X", "gstin": "x", "period": "102026",
                                                         "language": "hi-IN", "receiver": "R"}),
                               ("put", f"/api/clients/{kaveri}/gstr2b", None),
                               ("put", f"/api/clients/{kaveri}/books", None),
                               ("post", f"/api/clients/{kaveri}/cancelled", {"gstin": "x", "effective_from": "2026-07-01"}),
                               ("delete", f"/api/clients/{kaveri}/people/owner", None),
                               ("post", "/api/clients/sample", None)):
        r = getattr(c, method)(path, **({"json": body} if body else {}))
        assert r.status_code == 403, (path, r.status_code)


def test_reset_restores_start_up(tmp_path):
    c = visitor(practice_app(tmp_path))
    sri = ids(c)[next(n for n in ids(c) if n.startswith("Sri Lakshmi"))]
    before = case_rows(c, sri)
    cid = approve_first(c, sri)
    assert case_rows(c, sri)[cid] != before[cid]
    assert c.post("/api/demo/reset").status_code == 200
    assert case_rows(c, sri) == before


def test_full_demo_drops_the_idlest(tmp_path, monkeypatch):
    """Never "busy": a full demo makes room by dropping the copy clicked least recently."""
    now = [1000.0]
    monkeypatch.setattr(workspaces, "clock", lambda: now[0])
    monkeypatch.setattr(workspaces, "MAX_PRACTICES", 1)
    app = practice_app(tmp_path)
    first = visitor(app)
    second = visitor(app)
    assert first.get("/api/me").status_code == 401 and second.get("/api/me").status_code == 200


def test_dropped_copy_ids_are_never_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(workspaces, "MAX_PRACTICES", 1)
    app = practice_app(tmp_path)
    first = visitor(app)
    old = set(ids(first).values())
    second = visitor(app)
    assert not old & set(ids(second).values())


def test_polling_is_not_activity(tmp_path, monkeypatch):
    """A forgotten tab keeps polling; only clicks keep a copy."""
    now = [1000.0]
    monkeypatch.setattr(workspaces, "clock", lambda: now[0])
    monkeypatch.setattr(workspaces, "MAX_PRACTICES", 2)
    app = practice_app(tmp_path)
    polling, clicking = visitor(app), visitor(app)
    now[0] += 60
    case_rows(polling, ids(polling)["Kaveri Textiles"])
    approve_first(clicking, ids(clicking)["Kaveri Textiles"])
    now[0] += 60
    visitor(app)
    assert polling.get("/api/me").status_code == 401 and clicking.get("/api/me").status_code == 200


def test_building_a_copy_never_blocks_other_requests(tmp_path, monkeypatch):
    import threading
    import time
    slow = practice.start_up
    monkeypatch.setattr(workspaces, "start_up", lambda *a: (time.sleep(1.5), slow(*a)))
    app = practice_app(tmp_path)
    with TestClient(app) as c:
        assert c.post("/api/demo/start").status_code == 200
        kaveri = ids(c)["Kaveri Textiles"]
        t = threading.Thread(target=lambda: c.get(f"/api/w/{kaveri}/cases"))
        t.start()
        time.sleep(0.3)
        t0 = time.time()
        assert c.get("/api/mode").status_code == 200
        assert time.time() - t0 < 0.5
        t.join()


def test_many_visitors_at_once(tmp_path, monkeypatch):
    import threading
    monkeypatch.setattr(workspaces, "MAX_PRACTICES", 3)
    app = practice_app(tmp_path)
    codes = []
    clients = [TestClient(app, headers={"x-forwarded-for": f"10.0.0.{i}"}) for i in range(10)]
    threads = [threading.Thread(target=lambda c=c: codes.append(c.post("/api/demo/start").status_code)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert codes == [200] * 10


def test_idle_practice_is_dropped(tmp_path, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(workspaces, "clock", lambda: now[0])
    app = practice_app(tmp_path)
    old = visitor(app)
    now[0] += workspaces.IDLE + 1
    visitor(app)
    assert old.get("/api/me").status_code == 401


def test_one_address_gets_ten_practices_a_day(tmp_path):
    app = practice_app(tmp_path)
    for _ in range(workspaces.PER_IP):
        visitor(app)
    assert TestClient(app).post("/api/demo/start").status_code == 429


def test_mode_names_the_stage_language(tmp_path):
    app = make_real_app(tmp_path, functools.partial(make_app), practice=PRACTICE, sample_lang="hi-IN")
    c = visitor(app)
    assert c.get("/api/mode").json()["lang"] == "hi-IN"
    sample = next(x for x in c.get("/api/today").json()["needs_you"] if x["client"] == "Sri Lakshmi Agro Traders")
    assert sample["language"] == "hi-IN"  # the sample shop is served in the stage's language


def test_stage_reply_reaches_the_latest_asked_case(tmp_path, monkeypatch):
    """On stage the phone is the one demo chat: a reply goes to the case whose question went out last."""
    from gstagent.agent import demo as agent_demo
    from gstagent.channels import live
    from test_workspaces import FakeTelegram, text

    sent = []
    monkeypatch.setattr(live, "deliver", lambda item, *a, **k: sent.append(item["case_id"]) or "Telegram, demo chat")
    app = make_real_app(tmp_path, functools.partial(make_app, classify=agent_demo.offline_classify,
                                                    translate=agent_demo.offline_translate),
                        channel="telegram", tg=FakeTelegram(), practice=PRACTICE)
    c = visitor(app)
    kaveri, godavari = ids(c)["Kaveri Textiles"], ids(c)["Godavari Rice Mill"]
    first = next(k for k, v in case_rows(c, kaveri).items() if v == "waiting_approval" and k.startswith("W1:"))
    w = c.get(f"/api/w/{kaveri}/cases/{first}").json()["waiting"]
    c.post(f"/api/w/{kaveri}/cases/{first}/approve", json={"approve": True, "sha256": w["sha256"]})
    second = next(k for k, v in case_rows(c, godavari).items() if v == "waiting_approval" and k.startswith("W1:"))
    w = c.get(f"/api/w/{godavari}/cases/{second}").json()["waiting"]
    c.post(f"/api/w/{godavari}/cases/{second}/approve", json={"approve": True, "sha256": w["sha256"]})
    assert sent[-2:] == [first, second]
    app.on_message(text("demo-chat", "never ordered"))
    assert case_rows(c, godavari)[second] != "waiting_reply"
    assert case_rows(c, kaveri)[first] == "waiting_reply"


def test_every_practice_text_is_recorded():
    """The demo is offline: every message any practice case can send has a recorded translation, in every language
    the sample shop can be served in (the demo's --lang)."""
    from gstagent.agent import demo as agent_demo
    from gstagent.language import LANGUAGES

    missing = []

    def recorded_only(text, lang):
        try:
            return agent_demo.offline_translate(text, lang)
        except Exception:
            missing.append((lang, text[:80]))
            raise

    practice.walk(recorded_only, [l for l in LANGUAGES if l != "en-IN"])
    assert not missing, f"{len(missing)} texts without a recording: uv run python -m gstagent.practice --record"


def test_landing_phone_shows_a_client_per_language(tmp_path):
    """The landing page's phone: each language's tab shows a real first question from a client served in it."""
    from gstagent.language import LANGUAGES

    app = practice_app(tmp_path)
    c = visitor(app)
    got = c.get("/api/demo/samples").json()
    assert [s["lang"] for s in got] == list(LANGUAGES)
    names = {s["trade_name"] for s in json.loads((data.DEFAULT_DIR / "practice.json").read_text())}
    english = got[0]["text"]
    for s in got:
        assert s["client"] in names and "invoice" in english and s["reply"]
        if s["lang"] != "en-IN":
            assert s["text"] != english and "Did this order arrive" not in s["text"], s["lang"]
            assert s["text"] != s["text_en"], f"{s['lang']}: the message has no translation, so it went out in English"
    assert len({s["client"] for s in got}) == len(got)  # a different client for each language, English too
    # "Follow this invoice": the visitor's own copy of that client has the very case the phone shows
    mine = {x["name"]: x["id"] for x in c.get("/api/clients").json()}
    case = c.get(f"/api/w/{mine[got[0]['client']]}/cases/{quote(got[0]['case_id'], safe='')}")
    assert case.status_code == 200 and case.json()["case_id"] == got[0]["case_id"]
    # every language's sample is still in play in a visitor's copy: following it leaves something to do
    for s in got:
        one = c.get(f"/api/w/{mine[s['client']]}/cases/{quote(s['case_id'], safe='')}").json()
        assert one["status"] not in ("resolved", "declined"), (s["lang"], one["status"])
    # the slip beside the phone shows that case's own figures
    facts = case.json()["facts"]
    assert all(got[0][k] == facts[k] for k in ("supplier", "invoice_no", "invoice_date", "value"))


def test_landing_offers_a_bill_of_each_other_kind(tmp_path):
    """Beside the shop's question: a bill the supplier must fix (W2) and a supplier whose registration was cancelled
    (W3), each from its own client, each on a case still open in the visitor's copy, with that case's own figures."""
    app = practice_app(tmp_path)
    c = visitor(app)
    got = c.get("/api/demo/bills").json()
    assert [b["kind"] for b in got] == ["W2", "W3"] and len({b["client"] for b in got}) == 2
    mine = {x["name"]: x["id"] for x in c.get("/api/clients").json()}
    for b in got:
        one = c.get(f"/api/w/{mine[b['client']]}/cases/{quote(b['case_id'], safe='')}").json()
        assert one["status"] not in ("resolved", "declined") and one["facts"]["supplier"] == b["supplier"]
        assert b["amount"] == one["facts"]["at_risk" if b["kind"] == "W2" else "exposed_tax"]
    w2, w3 = got
    assert w2["invoice_no"] and w2["invoice_date"] and w3["effective_from"]
    assert w2["lang"] != "en-IN" and w2["text_en"] and w3["to"] == "CA" and len(w3["bills"]) >= 1


def test_landing_steps_carry_the_real_checks(tmp_path):
    """Every bill on the landing, in every language, carries what its steps show: the draft awaiting approval with the
    hash a person approves, the real number guard blocking a changed amount, and the rule cards with their citations."""
    app = practice_app(tmp_path)
    c = visitor(app)
    mine = {x["name"]: x["id"] for x in c.get("/api/clients").json()}
    for b in c.get("/api/demo/samples").json() + c.get("/api/demo/bills").json():
        assert len(b["sha256"]) == 64 and b["text"]
        g = b["guard"]
        assert g["blocked"] and g["fake"] in g["text"] and g["real"] in b["text"] and not g["approval_still_valid"]
        assert b["rules"] and all(r["id"] and r["citation"] for r in b["rules"])
        # the steps after approval: the case driven to its end in a throwaway copy, and the client's GSTR-3B pack
        end = b["later"]
        assert end["outcome"] and end["timeline"] and Decimal(end["gstr3b"]["ready"]) > 0 and end["gstr3b"]["not_in_4a"]
        assert ("W2" in b["case_id"]) == (end["decision"] is None)  # the supplier's fix needs no CA decision
        if end["decision"]:
            assert end["decision"]["options"] and ("reject" in end["decision"]["options"]) == ("W1" in b["case_id"])
        # "Open the return pack" shows the same figure: the visitor's own copy of that client
        theirs = c.get(f"/api/w/{mine[b['client']]}/gstr3b").json()["table4"]
        assert end["gstr3b"]["ready"] == next(r for r in theirs if r["code"] == "4(A)(5)")["total"], b["client"]
    read = c.get("/api/demo/bill-read").json()
    assert read["fields"][0] == {"label": "Supplier", "value": "NANDI HARDWARE"}
    assert {"label": "Invoice number", "value": "NH/2291"} in read["fields"]


def test_the_first_visitor_gets_a_copy_already_built(tmp_path, monkeypatch):
    monkeypatch.setattr(workspaces, "SPARE_AFTER", 3600)  # the next spare waits; this test doesn't
    app = make_real_app(tmp_path, functools.partial(make_app), practice=PRACTICE, warm=True)
    with TestClient(app) as first:
        assert app.spare_ready.wait(120)  # built at start-up, before anyone asked
        built = []
        monkeypatch.setattr(workspaces, "start_up", lambda *a: built.append(a))  # counts the builds from now on
        assert first.post("/api/demo/start").status_code == 200
        t = first.get("/api/today").json()
        assert t["scope"]["clients"] == 15 and t["scope"]["counted_only"] == 0
        assert built == [] and not app.spare_ready.is_set()  # nothing left to build for the first visitor
        second = TestClient(app)
        second.post("/api/demo/start")  # no spare left: a copy of their own, built as before
        second.get("/api/today")
        assert set(ids(second).values()).isdisjoint(ids(first).values()) and len(ids(second)) == 15 and built


def test_only_the_shop_on_the_sample_bills_offers_them(tmp_path):
    """The sample bills are made out to Sri Lakshmi Agro Traders; in another client they would only fail the buyer check."""
    c = visitor(practice_app(tmp_path))
    mine = ids(c)
    lakshmi = next(v for k, v in mine.items() if k.startswith("Sri Lakshmi"))
    assert len(c.get(f"/api/w/{lakshmi}/bills").json()["samples"]) == 4
    assert c.get(f"/api/w/{mine['Kaveri Textiles']}/bills").json()["samples"] == []


def test_the_landing_questions_are_ready_before_the_first_visitor(tmp_path):
    practice._samples.cache_clear()
    with TestClient(make_real_app(tmp_path, functools.partial(make_app), practice=PRACTICE, warm=True)):
        for _ in range(600):  # built in the background at start-up: building takes a few seconds
            if practice._samples.cache_info().currsize:
                break
            time.sleep(0.1)
        assert practice._samples.cache_info().currsize == 1


def test_a_visitor_during_the_start_up_build_waits_for_it(monkeypatch):
    built = []

    @functools.cache
    def slow():
        built.append(1)
        time.sleep(0.3)
        return [{"lang": "en-IN"}]

    monkeypatch.setattr(practice, "_samples", slow)
    got = []
    callers = [threading.Thread(target=lambda: got.append(practice.samples())) for _ in range(3)]
    for t in callers:
        t.start()
    for t in callers:
        t.join()
    assert len(built) == 1 and got == [[{"lang": "en-IN"}]] * 3  # built once, not once per caller


DEMO = {"email": "demo@vouchsafe.app", "password": "demopass1"}


def demo_app(tmp_path, supabase, monkeypatch):
    monkeypatch.setenv("DEMO_LOGIN_PASSWORD", "demopass1")
    supabase.users[DEMO["email"]] = "demopass1"
    return practice_app(tmp_path)


def test_mode_shows_the_demo_login(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_LOGIN_PASSWORD", "demopass1")
    m = TestClient(practice_app(tmp_path)).get("/api/mode").json()
    assert m["demo_login"] == DEMO and m["signup_open"] is False


def test_demo_login_keeps_this_browsers_copy(tmp_path, supabase, monkeypatch):
    c = visitor(demo_app(tmp_path, supabase, monkeypatch))
    before = c.get("/api/me").json()
    assert before["demo_in"] is False
    r = c.post("/api/auth/signin", json={"email": " Demo@Vouchsafe.app ", "password": "demopass1"})
    assert r.status_code == 200
    after = c.get("/api/me").json()
    assert after["id"] == before["id"] and after["demo_in"] is True


def test_two_demo_logins_never_share_a_copy(tmp_path, supabase, monkeypatch):
    app = demo_app(tmp_path, supabase, monkeypatch)
    a, b = TestClient(app), TestClient(app)
    for c in (a, b):
        assert c.post("/api/auth/signin", json=DEMO).status_code == 200
    assert a.get("/api/me").json()["id"] != b.get("/api/me").json()["id"]


def test_a_strangers_wrong_tries_never_lock_the_demo_login(tmp_path, supabase, monkeypatch):
    c = TestClient(demo_app(tmp_path, supabase, monkeypatch))
    for _ in range(8):
        assert c.post("/api/auth/signin", json={**DEMO, "password": "wrong-pass"}).status_code == 400
    assert c.post("/api/auth/signin", json=DEMO).status_code == 200  # the password is public: nobody is locked out


def test_demo_login_works_while_supabase_is_down(tmp_path, supabase, monkeypatch):
    app = demo_app(tmp_path, supabase, monkeypatch)
    supabase.down = True
    assert TestClient(app).post("/api/auth/signin", json=DEMO).status_code == 200


def test_public_sign_up_is_limited_per_address(tmp_path, supabase):
    c = TestClient(practice_app(tmp_path))
    for i in range(workspaces.PER_IP):
        r = c.post("/api/auth/signup", json={"email": f"u{i}@ca.in", "name": "CA", "password": "longpass1"})
        assert r.status_code == 200
    assert c.post("/api/auth/signup", json={"email": "x@ca.in", "name": "CA", "password": "longpass1"}).status_code == 429


def test_dropped_copy_gets_a_fresh_one_on_demo_login(tmp_path, supabase, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(workspaces, "clock", lambda: now[0])
    app = demo_app(tmp_path, supabase, monkeypatch)
    old = visitor(app)
    now[0] += workspaces.IDLE + 1
    visitor(app)  # drops the idle copy
    assert old.get("/api/me").status_code == 401
    assert old.post("/api/auth/signin", json=DEMO).status_code == 200
    assert old.get("/api/me").json()["demo_in"] is True


def test_public_sign_up_makes_the_account_only(tmp_path, supabase):
    c = TestClient(practice_app(tmp_path))
    body = {"email": "c@ca.in", "name": "CA", "password": "longpass1"}
    assert c.post("/api/auth/signup", json=body).json() == {"ok": True, "ready": True}
    assert supabase.users["c@ca.in"] == "longpass1"
    assert c.get("/api/me").status_code == 401
    assert c.post("/api/auth/signin", json={"email": "c@ca.in", "password": "longpass1"}).json() == {"ok": True, "ready": True}
    assert c.get("/api/me").status_code == 401
    assert c.post("/api/auth/signup", json={**body, "email": DEMO["email"]}).status_code == 400


def test_demo_login_without_supabase_needs_no_password(tmp_path):
    c = TestClient(practice_app(tmp_path))
    assert c.post("/api/auth/signin", json={"email": DEMO["email"], "password": "anything"}).status_code == 200
    assert c.get("/api/me").json()["demo_in"] is True


def test_a_small_demo_takes_the_visitors_own_files(tmp_path):
    """--only: the demo login, the chosen sample clients, and the visitor's own client and uploads beside them."""
    import csv
    import io
    import json as js

    two = [s for s in PRACTICE if s["slug"] in ("shree-balaji-hardware", "godavari-rice-mill")]
    c = visitor(make_real_app(tmp_path, functools.partial(make_app), practice=two, own=True))
    assert sorted(ids(c)) == ["Godavari Rice Mill", "Shree Balaji Hardware"]
    assert c.get("/api/mode").json()["own"] is True  # the page shows Add client and Files
    assert c.put(f"/api/clients/{ids(c)['Godavari Rice Mill']}/books", content="x").status_code == 409  # samples stay fixed
    r = c.post("/api/clients", json={"trade_name": "Sri Lakshmi Agro Traders", "gstin": "29KEMPR1791C1ZW",
                                      "period": "102026", "language": "hi-IN", "receiver": "Manju"})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    assert c.get("/api/today").status_code == 200  # a client with no files yet doesn't break Today
    two_b = js.loads((data.DEFAULT_DIR / "gstr2b_102026.json").read_text())
    for s in two_b["data"]["docdata"]["b2b"]:
        s["inv"] = [i for i in s["inv"] if i["inum"] in ("CP/7781", "SGT/5704")]
    two_b["data"]["docdata"] = {"b2b": [s for s in two_b["data"]["docdata"]["b2b"] if s["inv"]]}
    rows = list(csv.DictReader(io.StringIO((data.DEFAULT_DIR.parents[1] / "tests/fixtures/uploads/purchase_register.csv").read_text())))
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(r for r in rows if r["invoice_no"] == "SGT/5704")
    assert c.put(f"/api/clients/{cid}/gstr2b", content=js.dumps(two_b)).status_code == 200
    assert c.put(f"/api/clients/{cid}/books", content=out.getvalue()).status_code == 200
    assert case_rows(c, cid) == {"W1:29CHCFC7955B1Z0|CP/7781": "waiting_approval"}
