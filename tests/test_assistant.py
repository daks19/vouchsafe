"""Ask Vouchsafe: answers only from computed figures, refuses to act, abstains on anything else. Offline."""

import json

import pytest
from fastapi.testclient import TestClient

from gstagent import assistant, dashboard, guard


@pytest.fixture
def client():
    return TestClient(dashboard.make_app())


def ask(c, q, **more):
    r = c.post("/api/ask", json={"question": q, **more})
    assert r.status_code == 200, r.text
    return r.json()


def test_common_questions_are_answered_from_the_figures(client):
    assert ask(client, "How much GST is in question?")["text"] == (
        "₹38,637 of GST is at stake on 6 open cases: ₹27,477 held back on 7 bills and ₹11,160 on 1 invoice on the "
        "portal with no shop bill.")  # the same figures as the Cases page, the Return pack and the owner's card
    rows = ask(client, "How much GST is in question?")["rows"]["rows"]  # each part, then the total the text states
    assert rows == [["Held back", "7 bills", "₹27,477"], ["On the portal, no bill", "1 invoice", "₹11,160"],
                    ["Total at stake", "8 lines", "₹38,637"]]
    a = ask(client, "How much can we claim this month?")
    assert "₹1,61,820.50 on 30 bills" in a["text"] and a["links"] == [{"label": "Return pack", "href": "#return-pack"}]
    a = ask(client, "Which bills are missing in GSTR-2B?")
    assert a["text"].startswith("3 bills not reported in GSTR-2B") and "UL/131, GST ₹3,330" in a["text"]
    assert ask(client, "When is the next return due?")["text"].startswith("GSTR-3B for this period is due on ")


def test_a_supplier_question_lists_each_of_its_cases_with_links(client):
    a = ask(client, "What's happening with Chamundi?")
    assert a["intent"] == "case" and len(a["links"]) == 2  # the missing bill (W1) and the cancelled registration (W3)
    assert "CP/7781: waiting for your approval" in a["text"] and "+91" not in a["text"]
    one = ask(client, "status of TSW/1489")
    assert one["links"] == [{"label": "Open Tumkur Steel Works TSW/1489", "href": "#case/0/W2%3AB032"}]
    assert "GST at risk: ₹1,620" in one["text"]


def test_it_refuses_to_file_pay_or_send(client):
    for q in ("File the return for me", "pay the GST", "send the message to Manju"):
        a = ask(client, q)
        assert a["intent"] == "act" and a["text"].startswith("I can't do that.")


def test_it_abstains_and_suggests_on_anything_else(client):
    a = ask(client, "tell me a joke")
    assert a["intent"] == "other" and a["links"] == [] and a["suggest"]


def test_every_answer_passes_the_number_guard(client):
    with dashboard.TestClient(dashboard.make_app()) as c:
        for q in assistant.SUGGEST + ["Chamundi", "TSW/1489", "file it"]:
            a = ask(c, q)
            assert "I can't answer that from this client's figures" not in a["text"], q


def test_the_live_router_only_picks_the_question_type(client, monkeypatch):
    seen = {}

    def fake(content, schema, effort="medium"):
        seen["prompt"] = content[0]["text"]
        return json.dumps({"intent": "case", "name": "Tumkur Steel Works"})
    monkeypatch.setattr(assistant, "ask_json", fake)
    ctx = assistant.context("102026", __import__("datetime").date(2026, 11, 26),
                            [{"case_id": "W2:B032", "title": "Tumkur Steel Works TSW/1489", "supplier": "Tumkur Steel Works",
                              "invoice_no": "TSW/1489", "status": "waiting_supplier", "reason": "Waiting for the supplier.",
                              "href": "#case/0/W2%3AB032", "stake": ("GST at risk", __import__("decimal").Decimal("1620"))}],
                            (__import__("decimal").Decimal("0"), 0), [], None)
    a = assistant.answer("ट्यूमकुर स्टील का क्या हुआ? GSTIN 29ABCDE1234F1Z5", ctx, live=True)
    assert a["intent"] == "case" and "₹1,620" in a["text"]
    assert "29ABCDE1234F1Z5" not in seen["prompt"]  # IDs are masked before the AI sees the question


def test_a_language_without_a_recording_says_so_offline(client):
    a = ask(client, "What needs me now?", lang="hi-IN")
    assert a["lang"] == "en-IN" and "needs the live AI" in a["note"]
    assert client.post("/api/ask", json={"question": "x", "lang": "xx"}).status_code == 422
    assert client.post("/api/ask", json={"question": ""}).status_code == 422


def test_guard_would_block_an_invented_figure():
    assert not guard.check("₹99,999 is in question.", ["38637"]).ok


def test_answers_carry_their_sources_and_rows(client):
    m = ask(client, "Which bills are missing in GSTR-2B?")
    assert [r[1] for r in m["rows"]["rows"]] == ["BE/6074", "BE/5633", "UL/131"]
    assert m["rows"]["rows"][2][2] == "₹3,330" and m["rows"]["hrefs"][0] == "#missing?row=BE/6074"
    assert m["sources"] == [{"label": "Still missing", "href": "#missing", "kind": "page"}]
    assert m["scope"] == {"period": "10-2026"}
    due = ask(client, "When is the next return due?")
    assert due["sources"][0]["kind"] == "rule" and due["rows"] is None
    assert ask(client, "What is the capital of France?")["sources"] == []
    assert ask(client, "File my GSTR-3B now")["sources"] == []
    need = ask(client, "What needs me now?")
    assert len(need["rows"]["rows"]) == len(need["rows"]["hrefs"]) == 5
    assert all(h.startswith("#case/") for h in need["rows"]["hrefs"])
    total = ask(client, "How much GST is in question?")
    assert [r[2] for r in total["rows"]["rows"]] == ["₹27,477", "₹11,160", "₹38,637"]
    assert total["sources"][0]["href"] == "#return-pack"


def test_briefing_combines_existing_guarded_answers(client):
    a = ask(client, "Give me my compliance briefing")
    assert a["intent"] == "brief"
    for q in ("What needs me now?", "How much GST is in question?", "How much can we claim this month?", "When is the next return due?"):
        assert ask(client, q)["text"] in a["text"]
    assert len({r["href"] for r in a["sources"]}) == len(a["sources"])
