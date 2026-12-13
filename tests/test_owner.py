"""The owner's view: figures from Python, recorded translations carry them exactly, approvals stay hash-bound."""

import re
from decimal import Decimal

from fastapi.testclient import TestClient

from gstagent import dashboard, guard, language, owner


def client() -> TestClient:
    return TestClient(dashboard.make_app())


def test_every_language_has_every_line_and_keeps_the_figures():
    for line in owner.LINES:
        n = line.count("{}")
        filled = line.format(*[f"{i + 1}7" for i in range(n)])
        for lang in [x for x in language.LANGUAGES if x != "en-IN"]:
            out = owner.say(filled, lang, translate=None)  # None: any live call would blow up
            assert out != filled and guard.same_figures(filled, out), (lang, line)
            assert language.in_script(out, lang), (lang, out)


def test_cards_in_every_language_and_english_note_when_one_is_missing(monkeypatch):
    with client() as c:
        ta = c.get("/api/owner?lang=ta-IN").json()
        assert {"due", "held", "money", "waiting"} <= {x["id"] for x in ta["cards"]}
        assert all(x["lang"] == "ta-IN" for x in ta["cards"]) and ta["audio"] is False
        for lang in language.LANGUAGES:
            got = c.get(f"/api/owner?lang={lang}").json()
            assert all(x["lang"] == lang for x in got["cards"]), lang
            assert all(x["lang"] == lang for x in got["labels"].values()), lang
        monkeypatch.setattr(owner, "RECORDED", {})  # no record: offline shows English and says so
        bn = c.get("/api/owner?lang=bn-IN").json()["cards"]
        assert bn[0]["lang"] == "en-IN" and "Shown in English" in bn[0]["note"]
        assert c.get("/api/owner?lang=xx-IN").status_code == 422
        assert c.get("/api/owner/speak?card=due").status_code == 404  # offline: no audio


def test_send_needs_the_hash_of_the_text_shown():
    with client() as c:
        card = next(x for x in c.get("/api/owner?lang=hi-IN").json()["cards"] if x["id"].startswith("approve:"))
        facts = c.get(f"/api/cases/{card['case_id'].replace('|', '%7C').replace('/', '%2F')}").json()["facts"]
        assert (card["invoice_no"], card["supplier"]) == (facts.get("invoice_no"), facts.get("supplier"))  # which bill
        url = f"/api/cases/{card['case_id'].replace('|', '%7C').replace('/', '%2F')}/approve"
        assert c.post(url, json={"approve": True, "sha256": "wrong"}).status_code == 409
        assert c.post(url, json={"approve": True, "sha256": card["message"]["sha256"]}).status_code == 200
        assert f"approve:{card['case_id']}" not in {x["id"] for x in c.get("/api/owner").json()["cards"]}


def test_owner_view_opens_in_the_owners_own_language():
    with TestClient(dashboard.make_app(lang="mr-IN")) as c:
        assert c.get("/api/owner").json()["lang"] == "mr-IN"  # not English: the page shows what the server sends
        assert c.get("/api/owner?lang=hi-IN").json()["lang"] == "hi-IN"


def test_held_back_counts_book_bills_only_and_the_portal_invoice_stands_apart():
    c = TestClient(dashboard.make_app(lang="ta-IN"))
    en = {x["id"]: x for x in c.get("/api/owner?lang=en-IN").json()["cards"]}
    assert en["held"]["lines"][0] == "Bills held back, not claimed for now: 7."
    assert not any("GST portal" in line for line in en["held"]["lines"])
    assert en["no_bill"]["lines"] == ["On the GST portal, but you have no bill: 1."]
    assert en["money"]["lines"][0].startswith("GST credit not claimed for now: ₹27,477.")
    ta = {x["id"]: x for x in c.get("/api/owner?lang=ta-IN").json()["cards"]}
    assert ta["held"]["lang"] == ta["no_bill"]["lang"] == "ta-IN"  # recorded lines: no English fallback


def test_owner_says_the_saved_language_and_settings_shows_it_too():
    from fastapi.testclient import TestClient
    from gstagent import dashboard
    c = TestClient(dashboard.make_app(lang="ta-IN"))
    got = c.get("/api/owner?lang=hi-IN").json()
    assert (got["lang"], got["saved_lang"]) == ("hi-IN", "ta-IN")
    assert c.get("/api/settings").json()["business"]["language"] == "Tamil"


def morning(c, lang="en-IN"):
    got = c.get(f"/api/owner?lang={lang}").json()
    return got, next(x for x in got["cards"] if x["id"] == "morning")


def test_the_morning_note_leads_and_its_supplier_figure_is_no_more_than_the_money_card():
    with client() as c:
        got, m = morning(c)
        assert got["cards"][0]["id"] == "morning" and m["lines"][0] == owner.MORNING
        money = next(x for x in got["cards"] if x["id"] == "money")
        top = next(x for x in m["lines"] if x.startswith("The largest part"))
        hold = next(x for x in m["lines"] if x.startswith("If you pay"))
        fig = lambda s: Decimal(re.search(r"₹([\d,]+(?:\.\d\d)?)", s).group(1).replace(",", ""))
        assert fig(top) == fig(hold) <= Decimal(money["figure"]) and m["supplier"]
        assert any(x in (owner.NOT_ASKED,) or x.startswith("We last asked") for x in m["lines"])


def test_the_morning_note_is_recorded_in_every_language():
    with client() as c:
        for lang in language.LANGUAGES:
            _, m = morning(c, lang)
            assert m["lang"] == lang and m["note"] is None, lang


def test_sending_the_note_needs_the_hash_and_is_recorded_in_the_audit_trail():
    with client() as c:
        _, m = morning(c, "hi-IN")
        assert c.post("/api/owner/note", json={"lang": "hi-IN", "sha256": "0" * 64}).status_code == 409
        assert c.post("/api/owner/note", json={"lang": "hi-IN", "sha256": m["sha256"]}).json() == {"sent": "simulated channel"}
        audit = c.get("/api/audit").json()
        sent = [e for e in audit["events"] if e["kind"] == "ca.note_sent"]
        assert len(sent) == 1 and sent[0]["case_id"] == "OWNER"
        assert c.post("/api/audit/verify", json=audit).json()["ok"] is True


def test_an_assistant_cannot_send_the_note():
    with client() as c:
        _, m = morning(c)
        r = c.post("/api/owner/note", json={"lang": "en-IN", "sha256": m["sha256"]}, headers={dashboard.ROLE_HEADER: "assistant"})
        assert r.status_code == 403
