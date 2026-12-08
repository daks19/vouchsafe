"""The owner's read-back before filing: computed figures only, same numbers in every language, hash-bound yes."""

from fastapi.testclient import TestClient

from gstagent import dashboard, readback
from gstagent.llm import LLMError
from gstagent.mock_gstn.app import app as mock_app


def client():
    TestClient(mock_app).post("/mock-gstn/reset")
    return TestClient(dashboard.make_app(lang="ta-IN"))


def test_read_back_lists_what_is_held_and_what_moves_to_a_later_month():
    c = client()
    rb = c.get("/api/readback").json()
    text = rb["text_en"] or rb["text"]  # the demo shows the recorded Tamil, with the English beside it
    assert "31 bills match what your suppliers filed, with GST of ₹1,61,970.50" in text  # W3's 3 bills not counted
    assert "Chamundi Packaging: 3 bills, GST ₹16,047" in text and "BE/6074: GST ₹4,320 not claimed" in text
    assert "SIMULATED" in text and "later month" not in text

    cid = "W2:B029"  # the supplier files GSTR-1A: that credit moves to a later month
    run = c.get("/api/cases").json()["run"]
    c.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": c.get(f"/api/cases/{cid}").json()["waiting"]["sha256"]})
    c.post(f"/api/cases/{cid}/day", json={"run": run})
    text = c.get("/api/readback").json()["text"]
    assert "Comes in a later month:\n- Bharath Electricals invoice BE/6074: GST ₹4,320" in text


def test_owner_confirms_only_the_text_shown_and_only_while_it_still_holds():
    c = client()
    rb = c.get("/api/readback").json()
    assert not rb["confirmed"] and rb["lang"] == "ta-IN" and rb["text_en"]  # offline: the recorded Tamil
    assert c.post("/api/readback/confirm", json={"sha256": "other"}).status_code == 409
    assert c.post("/api/readback/confirm", json={"sha256": rb["sha256"]}).json()["confirmed"]
    assert c.get("/api/readback").json()["confirmed"]

    c.post("/api/bills", content=(dashboard.SAMPLE_BILLS / "nandi_missing_in_2b.png").read_bytes(),
           headers={"content-type": "image/png"})  # a new case: the confirmed text no longer holds
    rb2 = c.get("/api/readback").json()
    assert not rb2["confirmed"] and "NH/2291" in rb2["text"] and rb2["note"]  # new text, no record: English


def test_translation_must_carry_exactly_the_same_numbers():
    text = "GST ₹4,320 not claimed for now; 3 bills."
    same = readback.in_language(text, "hi-IN", lambda t, lang: "GST ₹4,320 अभी क्लेम नहीं; 3 bills.")
    assert same["text_en"] == text and same["lang"] == "hi-IN" and same["note"] is None
    dropped = readback.in_language(text, "hi-IN", lambda t, lang: "GST ₹4,320 अभी क्लेम नहीं।")
    assert dropped["text"] == text and "same numbers" in dropped["note"]

    def down(t, lang):
        raise LLMError("busy")
    assert readback.in_language(text, "kn-IN", down)["note"].startswith("Shown in English: no Kannada")


def test_each_line_says_who_really_decided():
    assert readback._state(None, "still being checked") == "still being checked"
    assert readback._state("The CA kept it Pending in IMS (SIMULATED).", "") == "your CA kept it Pending in IMS"
    assert readback._state("Marked Pending in IMS until the goods arrive (SIMULATED).", "") == \
        "marked Pending in IMS until the goods arrive"  # the owner approved this one, not the CA
    assert readback._state("The CA asked for the missing proof.", "x") == "your CA asked for the missing proof"
    assert readback._state("Closed by the CA: paid 4,000 in cash", "x") == "closed by your CA"  # free text left out


def test_read_back_goes_to_the_owners_phone_as_text_and_voice(monkeypatch):
    sent = []
    monkeypatch.setattr(dashboard.live, "deliver", lambda item: sent.append(item) or "Telegram text and voice note")
    monkeypatch.setattr(dashboard.language, "translate", lambda text, lang: text)  # no live LLM in tests
    TestClient(mock_app).post("/mock-gstn/reset")
    c = TestClient(dashboard.make_app(lang="hi-IN", channel="telegram"))
    rb = c.get("/api/readback").json()
    assert c.post("/api/readback/send", json={"sha256": "stale"}).status_code == 409
    r = c.post("/api/readback/send", json={"sha256": rb["sha256"]}).json()
    assert r["sent"] == "Telegram text and voice note" and not r["confirmed"]
    assert sent == [{"to": "owner", "lang": "hi-IN", "text": rb["text"], "voice": True}]  # voice: really sent
    assert client().post("/api/readback/send", json={"sha256": "x"}).status_code == 409  # nothing shown yet


def test_offline_the_read_back_is_sent_on_the_simulated_channel():
    c = client()
    rb = c.get("/api/readback").json()
    assert c.post("/api/readback/send", json={"sha256": rb["sha256"]}).json()["sent"] == "simulated channel"
    assert c.get("/api/readback").json()["sent"] == "simulated channel"


def test_a_bill_that_comes_in_late_is_counted_once_and_with_its_cancelled_supplier():
    c = client()
    photo = (dashboard.SAMPLE_BILLS / "chamundi_matches_2b.png").read_bytes()
    for _ in range(2):  # the second copy is a duplicate: still counted once
        c.post("/api/bills", content=photo, headers={"content-type": "image/png"})
    text = c.get("/api/readback").json()["text"]
    assert "31 bills match what your suppliers filed, with GST of ₹1,61,970.50" in text  # not a clean match
    assert "you have no bill" not in text  # the W1 line goes once its bill is in
    assert "Chamundi Packaging: 4 bills, GST ₹27,207" in text  # ₹16,047 + CP/7781's ₹11,160, Chamundi cancelled
