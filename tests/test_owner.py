"""The owner's view: figures from Python, recorded translations carry them exactly, approvals stay hash-bound."""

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
        url = f"/api/cases/{card['case_id'].replace('|', '%7C').replace('/', '%2F')}/approve"
        assert c.post(url, json={"approve": True, "sha256": "wrong"}).status_code == 409
        assert c.post(url, json={"approve": True, "sha256": card["message"]["sha256"]}).status_code == 200
        assert f"approve:{card['case_id']}" not in {x["id"] for x in c.get("/api/owner").json()["cards"]}


def test_owner_view_opens_in_the_owners_own_language():
    with TestClient(dashboard.make_app(lang="mr-IN")) as c:
        assert c.get("/api/owner").json()["lang"] == "mr-IN"  # not English: the page shows what the server sends
        assert c.get("/api/owner?lang=hi-IN").json()["lang"] == "hi-IN"
