"""Agent loop (LangGraph): W1, W2, W3 on the mock portal, approvals, restarts. Offline: replies are classified by stubs."""

import json
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from gstagent import data, language
from gstagent.agent import cases, demo, reply
from gstagent.agent.graph import Agent, _draft
from gstagent.matcher import reconcile
from gstagent.mock_gstn.app import app as mock_app

OUTWARD = {"shop.asked", "supplier.messaged", "ca.handoff", "ims.pending_saved"}


@pytest.fixture
def portal():
    p = TestClient(mock_app)
    p.post("/mock-gstn/reset")
    yield p
    p.post("/mock-gstn/reset")


def agent(portal, answer="never_ordered", db=":memory:", translate=demo.offline_translate):
    return Agent(portal, db=db, classify=lambda q, r: answer, today=demo.TODAY, translate=translate)


def w1_case():
    books = data.load_books()
    recs = data.portal_records_from_2b(data.load_json("gstr2b_102026.json"))
    todo = cases.from_matches(reconcile(books, recs, demo.RULES, cases.period_start("102026")), books, recs, "102026")
    return next(c for c in todo if c["workflow"] == "W1")


def strip(view):  # outcome and audit trail without times; snapshot hashes include the time taken, so mask them
    return view["outcome"], [(e["kind"], re.sub(r"snapshot [0-9a-f]{12}", "snapshot <hash>", e["summary"]))
                             for e in view["timeline"]]


# --- the milestone: three workflows, end to end, twice in a row ------------------------------------

def test_all_three_workflows_run_end_to_end_twice_in_a_row(portal):
    first = demo.run(agent(portal), portal)
    second = demo.run(agent(portal), portal)
    assert {k: strip(v) for k, v in first.items()} == {k: strip(v) for k, v in second.items()}
    out = {k: v["outcome"] for k, v in first.items()}
    assert out["W1:29CHCFC7955B1Z0|CP/7781"] == "The CA kept it Pending in IMS (SIMULATED)."
    assert out["W2:B029"].startswith("Supplier fixed it") and out["W2:B030"].startswith("Supplier fixed it")
    assert out["W2:B031"] == f"Closed by the CA: {demo.DEMO_REASON}"   # not in 2B: no IMS record to act on
    assert out["W2:B032"] == "The CA kept it Pending in IMS (SIMULATED)."   # wrong amount: the record is in IMS
    assert out["W3:29CHCFC7955B1Z0"] == "The CA asked for the missing proof."
    assert all(v["waiting"] is None for v in first.values())


def test_every_outward_action_comes_right_after_an_owner_approval(portal):
    for v in demo.run(agent(portal), portal).values():
        kinds = [e["kind"] for e in v["timeline"]]
        for i, k in enumerate(kinds):
            if k in OUTWARD:
                assert kinds[i - 1] == "owner.approved", (v["case_id"], kinds)
            if k == "ims.ca_saved":  # the CA's click is the approval for an IMS action they choose
                assert kinds[i - 1] == "ca.decided", (v["case_id"], kinds)


def test_w2_gstr1a_case_explains_credit_lands_next_period(portal):
    v = demo.run(agent(portal), portal)["W2:B029"]
    assert "GSTR-2B for Nov 2026" in v["outcome"]
    assert "GSTR-1A" in v["outbox"][0]["text"] and "29KEMPR1791C1ZW" in v["outbox"][0]["text"]


def test_w3_lists_exposed_bills_with_snapshots_and_evidence(portal):
    v = demo.run(agent(portal), portal)["W3:29CHCFC7955B1Z0"]
    pack = next(e["summary"] for e in v["timeline"] if e["kind"] == "ca.handoff")
    assert "3 bills" in pack and "₹16,047" in pack and "not binding" in pack and " of 7" not in pack
    assert "In the pack: tax invoices" in pack and "para 103(vi)" in pack and "the CA judges whether the proof is enough" in pack
    assert "toll receipts (the department may rely on toll data" in pack
    # says what was seen and when, never "at purchase": the snapshot is taken now, not on the purchase date
    assert "At purchase" not in pack and "GSTR-2B for 10-2026, observed " in pack and "(SIMULATED)" in pack
    assert pack.count("Status on the purchase date: not available.") == 1 and "Available for every bill: tax invoices" in pack
    assert len(v["snapshots"]) == 3 and all(len(s["sha256"]) == 64 for s in v["snapshots"])
    ev = {e["doc"]: e for e in v["evidence"]}  # the checklist the case page shows, one row per document
    assert ev["invoice"]["have"] == ev["invoice"]["of"] == 3 and ev["eway_bill"]["have"] == 0
    assert ev["eway_bill"]["named_in_judgment"] and not ev["bank_payment"]["named_in_judgment"]


def test_w3_active_supplier_closes_without_a_pack(portal):
    v = agent(portal).open(cases.cancellation("29CHCFC7955B1Z0", "102026"))
    assert v["waiting"] is None and "active" in v["outcome"]


# --- W1 branches ---------------------------------------------------------------------------------

def to_reply(a, c):
    a.open(c)
    return a.approve(c["case_id"])


def test_w1_still_coming_marks_pending_in_ims(portal):
    a, c = agent(portal, "still_coming"), w1_case()
    to_reply(a, c)
    v = a.answer(c["case_id"], "innu barbeku")
    assert v["waiting"]["action"] == "ims_pending"
    v = a.approve(c["case_id"])
    assert v["outcome"].startswith("Marked Pending") and "(SIMULATED)" in v["outcome"]
    ims = portal.get("/mock-gstn/ims", params={"gstin": data.load_profile().gstin, "rtnprd": "102026"}).json()
    assert next(r for r in ims["records"] if r["inum"] == "CP/7781")["action"] == "PENDING"


def test_w1_arrived_asks_for_the_bill(portal):
    a, c = agent(portal, "arrived"), w1_case()
    to_reply(a, c)
    a.answer(c["case_id"], "bantu")
    v = a.approve(c["case_id"])
    assert "bill photo requested" in v["outcome"] and "photo of the bill" in v["outbox"][-1]["text_en"]


def test_w1_unclear_twice_goes_to_the_ca(portal):
    a, c = agent(portal, "unclear"), w1_case()
    to_reply(a, c)
    v = a.answer(c["case_id"], "hmm")
    assert v["waiting"]["action"] == "message"   # asks again
    a.approve(c["case_id"])
    v = a.answer(c["case_id"], "hmm")
    assert v["waiting"]["action"] == "ca_handoff"


def test_ca_can_send_a_jan_ai_cafe_helper_once(portal):
    answers = iter(["unclear", "unclear", "arrived"])  # staff can't say twice; the cafe helper checks in person
    a, c = Agent(portal, classify=lambda q, r: next(answers), today=demo.TODAY, translate=demo.offline_translate), w1_case()
    to_reply(a, c)
    a.answer(c["case_id"], "hmm")
    a.approve(c["case_id"])
    v = a.answer(c["case_id"], "hmm")
    a.approve(c["case_id"])  # hand-off to the CA
    w = a.view(c["case_id"])["waiting"]
    assert "cafe_visit" in w["options"] and w["options"][-1] == "closed"
    v = a.decide(c["case_id"], "cafe_visit")
    assert v["waiting"]["action"] == "message" and v["waiting"]["to"].startswith("Kavya (JanAI Café helper")
    assert "Please visit" in (v["waiting"]["text_en"] or v["waiting"]["text"])
    v = a.approve(c["case_id"])
    assert v["waiting"]["type"] == "reply" and v["facts"]["assisted"] == "JanAI Café"
    v = a.answer(c["case_id"], "goods are in the godown")
    v = a.approve(c["case_id"])
    assert "bill photo requested" in v["outcome"]
    kinds = [e["kind"] for e in v["timeline"]]
    assert kinds.index("cafe.requested") < kinds.index("case.closed")


def test_no_second_cafe_visit(portal):
    answers = iter(["unclear", "unclear", "never_ordered"])
    a, c = Agent(portal, classify=lambda q, r: next(answers), today=demo.TODAY, translate=demo.offline_translate), w1_case()
    to_reply(a, c)
    a.answer(c["case_id"], "hmm")
    a.approve(c["case_id"])
    a.answer(c["case_id"], "hmm")
    a.approve(c["case_id"])
    a.decide(c["case_id"], "cafe_visit")
    a.approve(c["case_id"])
    a.answer(c["case_id"], "never came here")
    v = a.approve(c["case_id"])  # back to the CA
    assert v["waiting"]["type"] == "ca_decision" and "cafe_visit" not in v["waiting"]["options"]
    assert 'Manju (receives goods at the shop) replied: "hmm" then "hmm"; Kavya (JanAI Café helper, visits the shop) ' \
           'replied: "never came here"' in v["waiting"]["text"]


# --- approvals and memory ------------------------------------------------------------------------

def test_owner_decline_sends_nothing(portal):
    a, c = agent(portal), w1_case()
    a.open(c)
    v = a.approve(c["case_id"], yes=False)
    assert v["outbox"] == [] and v["outcome"].startswith("Owner declined")


def test_approval_must_carry_the_hash_of_the_text_shown(portal):
    a, c = agent(portal), w1_case()
    a.open(c)
    v = a.answer(c["case_id"], {"approve": True, "sha256": "0" * 64})
    assert v["outbox"] == [] and v["outcome"].startswith("Owner declined")


def test_case_survives_a_restart(portal, tmp_path):
    db = str(tmp_path / "cases.sqlite")
    a, c = agent(portal, db=db), w1_case()
    to_reply(a, c)
    a.close()
    b = agent(portal, db=db)                      # a new process, days later
    assert b.view(c["case_id"])["waiting"]["type"] == "reply"
    assert b.answer(c["case_id"], "illa")["waiting"]["action"] == "ca_handoff"


def test_opening_the_same_case_twice_does_nothing(portal):
    a, c = agent(portal), w1_case()
    a.open(c)
    assert len(a.open(c)["timeline"]) == 1


def test_a_demo_case_history_is_dated_on_the_demo_day_and_the_product_on_today(portal):
    from datetime import date
    from gstagent.agent.graph import ist_date, stamp
    a, c = agent(portal), w1_case()
    a.open(c)
    assert {ist_date(e["at"]) for e in a.view(c["case_id"])["timeline"]} == {f"{demo.TODAY:%d-%m-%Y}"}
    assert ist_date(stamp("x", "y")["at"]) == f"{date.today():%d-%m-%Y}"   # no demo day: the real date


def test_number_guard_blocks_a_figure_the_case_did_not_compute():
    s = {"facts": {"supplier": "X", "value": "100"}}
    _draft(s, "message", "Manju", "X for ₹100", then="send")
    with pytest.raises(ValueError, match="number guard"):
        _draft(s, "message", "Manju", "X for ₹150", then="send")


# --- reply understanding -------------------------------------------------------------------------

def test_reply_low_confidence_is_unclear_and_prompt_has_no_ids(monkeypatch):
    sent = []

    def fake(content, schema, effort="medium"):
        sent.append(content[0]["text"])
        return json.dumps({"answer": "never_ordered", "confidence": confidence})

    monkeypatch.setattr(reply, "ask_json", fake)
    confidence = 0.9
    assert reply.classify("Did CP/7781 arrive?", "illa") == "never_ordered"
    confidence = 0.3
    assert reply.classify("Did CP/7781 arrive?", "illa") == "unclear"
    assert not any(re.search(r"\d{2}[A-Z]{5}\d{4}[A-Z]", t) for t in sent)


# --- languages -----------------------------------------------------------------------------------

def fake_hindi(text, lang):  # keeps every figure, as the real translation must
    return "हिंदी: " + text


def test_messages_go_out_in_the_recipients_language(portal):
    first = demo.run(agent(portal, translate=fake_hindi), portal, shop_lang="ta-IN")
    langs = {v["case_id"]: v["outbox"][0]["lang"] for v in first.values() if v["outbox"]}
    assert langs["W1:29CHCFC7955B1Z0|CP/7781"] == "ta-IN"                   # the shop's language
    assert langs["W2:B029"] == "hi-IN" and langs["W2:B032"] == "te-IN"      # each supplier's own
    assert langs["W2:B031"] == "en-IN"
    m = first["W2:B029"]["outbox"][0]
    assert m["text"].startswith("हिंदी") and m["text_en"].startswith("Hello") and m["note"] is None


def test_owner_sees_both_texts_and_approval_binds_both(portal):
    a, c = agent(portal, translate=fake_hindi), w1_case()
    c["facts"]["lang"] = "hi-IN"
    w = a.open(c)["waiting"]
    assert w["lang"] == "hi-IN" and w["text"].startswith("हिंदी") and w["text_en"] and w["sha256"]


def test_a_translation_that_changes_a_number_is_not_sent(portal):
    a, c = agent(portal, translate=lambda t, lang: t.replace("73,160", "37,160")), w1_case()
    c["facts"]["lang"] = "hi-IN"
    w = a.open(c)["waiting"]
    assert w["lang"] == "en-IN" and "changed a number" in w["note"] and "73,160" in w["text"]


@pytest.mark.parametrize("lang", sorted(language.LANGUAGES))
def test_w1_runs_in_every_supported_language(portal, lang):
    a, c = Agent(portal, classify=lambda q, r: demo.SCRIPTED.get(r, "unclear"), today=demo.TODAY,
                 translate=fake_hindi), w1_case()
    c["facts"]["lang"] = lang
    v = demo.drive(a, portal, a.open(c)["case_id"], lang)
    assert v["outcome"] == "The CA kept it Pending in IMS (SIMULATED)." and demo.REPLIES[lang] in v["timeline"][3]["summary"]


def test_demo_has_a_reply_for_every_supported_language():
    assert set(demo.REPLIES) == set(language.LANGUAGES)


def test_translation_never_sees_a_gstin_or_pan(monkeypatch):
    sent = []

    def fake(content, schema, effort="medium"):
        sent.append(content[0]["text"])
        return json.dumps({"text": "अनुवाद " + content[0]["text"].split("\n\n", 1)[1]})

    monkeypatch.setattr(language, "ask_json", fake)
    out = language.translate("GSTIN 29KEMPR1791C1ZW, PAN KEMPR1791C, invoice BE/6074", "hi-IN")
    assert "29KEMPR1791C1ZW" in out and "KEMPR1791C" in out
    assert not any("KEMPR1791C" in t for t in sent)
    assert language.translate("same", "en-IN") == "same"


def test_translation_that_drops_an_id_is_refused(monkeypatch):
    monkeypatch.setattr(language, "ask_json", lambda c, s, effort="medium": json.dumps({"text": "no id here"}))
    with pytest.raises(language.LLMError):
        language.translate("GSTIN 29KEMPR1791C1ZW", "ta-IN")


def test_translation_in_the_wrong_script_is_refused(monkeypatch):
    for wrong in ("ಚಾಮುಂಡಿ ಪ್ಯಾಕೇಜಿಂಗ್ CP/7781",            # Kannada script for a Tamil reader (seen live)
                  "Namaste. Yeh bill CP/7781 hai"):          # Hindi in Latin letters
        monkeypatch.setattr(language, "ask_json", lambda c, s, effort="medium", w=wrong: json.dumps({"text": w}))
        with pytest.raises(language.LLMError, match="script"):
            language.translate("Bill CP/7781", "ta-IN" if "ಚ" in wrong else "hi-IN")


def test_one_word_in_a_foreign_script_is_refused(monkeypatch):
    # seen live: a Korean word inside a long Kannada sentence, too short to fail the nine-in-ten script share
    slipped = "ದಯವಿಟ್ಟು ಈ ಇನ್‌ವಾಯ್ಸ್‌들을 ಪರಿಶೀಲಿಸಿ ಮತ್ತು ನಮಗೆ ತಿಳಿಸಿ, ನಮ್ಮ ಅಂಗಡಿಯ ಲೆಕ್ಕಕ್ಕೆ ಇದು ಬೇಕಾಗಿದೆ"
    assert language.in_script(slipped, "kn-IN")
    monkeypatch.setattr(language, "ask_json", lambda c, s, effort="medium": json.dumps({"text": slipped}))
    with pytest.raises(language.LLMError, match="script"):
        language.translate("Please check these invoices.", "kn-IN")
    # seen live too: Hindi lines ending in the Chinese full stop
    monkeypatch.setattr(language, "ask_json", lambda c, s, effort="medium": json.dumps({"text": "यह बिल देखें。"}))
    with pytest.raises(language.LLMError, match="script"):
        language.translate("See this bill.", "hi-IN")
    # a name the English already carried in another script may stay
    named = "ಈ ಅಂಗಡಿಯ ಲೆಕ್ಕಪತ್ರ ಮತ್ತು ಬಿಲ್‌ಗಳನ್ನು ನೋಡುವವರು राम"
    monkeypatch.setattr(language, "ask_json", lambda c, s, effort="medium": json.dumps({"text": named}))
    assert language.translate("The books of this shop are kept by राम", "kn-IN") == named


def test_every_demo_reply_is_in_its_own_script():
    assert all(language.in_script(r, lang) for lang, r in demo.REPLIES.items() if lang in language.SCRIPTS)


def test_supplier_message_names_only_the_field_that_differs(portal):
    books = data.load_books()
    recs = data.portal_records_from_2b(data.load_json("gstr2b_102026.json"))
    todo = cases.from_matches(reconcile(books, recs, demo.RULES, cases.period_start("102026")), books, recs, "102026")
    c = next(c for c in todo if c["workflow"] == "W2")
    c["facts"].update(problem="amount_mismatch", filed_taxable=c["facts"]["taxable"], filed_date="2026-01-10",
                      lang="en-IN")
    text = agent(portal).open(c)["waiting"]["text"]
    assert "the date as 10-01-2026" in text and "taxable value" not in text


# --- the CA decides after every hand-off ----------------------------------------------------------

IMS_Q = {"gstin": data.load_profile().gstin, "rtnprd": "102026"}


def to_ca(portal, a=None):
    """W1 CP/7781 driven to the CA step: question approved, 'never ordered', hand-off approved."""
    a = a or agent(portal)
    c = w1_case()
    a.open(c)
    a.approve(c["case_id"])
    a.answer(c["case_id"], "No, we never ordered this.")
    return a, c["case_id"], a.approve(c["case_id"])


def w2_to_ca(portal, case_id):
    """A W2 case the supplier never fixes, driven through three portal checks to the CA step."""
    a = agent(portal)
    c = next(c for c in demo.cases_for(portal) if c["case_id"] == case_id)
    a.open(c)
    v = a.approve(case_id)
    while v["waiting"]["type"] == "event":
        v = demo.day_passes(a, portal, case_id)
    return a, a.approve(case_id)


def test_handoff_waits_for_the_ca_with_ims_options(portal):
    _, _, v = to_ca(portal)
    assert v["waiting"]["type"] == "ca_decision" and v["outcome"] is None
    assert v["waiting"]["options"] == ["accept", "pending", "reject", "cafe_visit", "closed"]
    assert v["waiting"]["record"]["key"] == "29CHCFC7955B1Z0|CP/7781" and v["waiting"]["missing"] == []
    assert "never ordered" in v["waiting"]["text"] and len(v["waiting"]["sha256"]) == 64


def test_ca_pending_is_saved_on_the_mock_ims(portal):
    a, cid, _ = to_ca(portal)
    v = a.decide(cid, "pending", note="ask the manager")
    assert v["outcome"] == "The CA kept it Pending in IMS (SIMULATED)." and v["waiting"] is None
    ims = portal.get("/mock-gstn/ims", params=IMS_Q).json()
    assert next(r for r in ims["records"] if r["key"] == "29CHCFC7955B1Z0|CP/7781")["action"] == "PENDING"
    assert [e["kind"] for e in v["timeline"]][-3:] == ["ca.decided", "ims.ca_saved", "case.closed"]
    assert "pending: ask the manager" in v["timeline"][-3]["summary"]


def test_ca_reject_happens_only_on_the_ca_click(portal):
    a, cid, _ = to_ca(portal)
    ims = portal.get("/mock-gstn/ims", params=IMS_Q).json()
    assert next(r for r in ims["records"] if r["inum"] == "CP/7781")["action"] == "NO_ACTION"
    assert a.decide(cid, "reject")["outcome"] == "The CA rejected it in IMS (SIMULATED)."
    ims = portal.get("/mock-gstn/ims", params=IMS_Q).json()
    assert next(r for r in ims["records"] if r["inum"] == "CP/7781")["action"] == "REJECTED"


def test_ca_closed_needs_a_reason_and_wrong_hash_is_refused(portal):
    a, cid, v = to_ca(portal)
    with pytest.raises(ValueError):
        a.decide(cid, "closed")
    with pytest.raises(ValueError):
        a.decide(cid, "closed", reason="   ")
    with pytest.raises(ValueError):
        a.decide(cid, "pending", sha256="0" * 64)
    with pytest.raises(ValueError):
        a.decide(cid, "wait_supplier")  # not offered: the record exists
    assert a.view(cid)["waiting"] == v["waiting"]  # refusals change nothing
    assert a.decide(cid, "closed", reason="Duplicate of CP/7780")["outcome"] == "Closed by the CA: Duplicate of CP/7780"


def test_a_bad_resume_value_is_refused_by_the_graph_too(portal):
    a, cid, v = to_ca(portal)
    w = a.answer(cid, {"choice": "reject", "sha256": "0" * 64})["waiting"]
    assert w["type"] == "ca_decision" and a.view(cid)["timeline"][-1]["kind"] == "ca.decision_refused"
    ims = portal.get("/mock-gstn/ims", params=IMS_Q).json()
    assert next(r for r in ims["records"] if r["inum"] == "CP/7781")["action"] == "NO_ACTION"


def test_w2_bill_missing_from_2b_gets_no_ims_buttons(portal):
    _, v = w2_to_ca(portal, "W2:B031")
    assert v["waiting"]["options"] == ["wait_supplier", "follow_up", "closed"] and v["waiting"]["record"] is None


def test_w2_wrong_amount_has_an_ims_record(portal):
    _, v = w2_to_ca(portal, "W2:B032")
    assert v["waiting"]["options"] == ["accept", "pending", "reject", "closed"]


def test_ca_wait_for_supplier_goes_back_to_portal_checks(portal):
    a, v = w2_to_ca(portal, "W2:B031")
    v = a.decide("W2:B031", "wait_supplier")
    assert v["waiting"] == {"type": "event", "waiting_for": "supplier to file GSTR-1A", "checks_done": 0}


def test_ca_follow_up_drafts_a_new_supplier_message(portal):
    a, v = w2_to_ca(portal, "W2:B031")
    v = a.decide("W2:B031", "follow_up")
    assert v["waiting"]["type"] == "approval" and v["waiting"]["action"] == "message"


def test_w3_ca_options_and_missing_documents(portal):
    a = agent(portal)
    c = next(c for c in demo.cases_for(portal) if c["workflow"] == "W3")
    a.open(c)
    v = a.approve(c["case_id"])
    assert v["waiting"]["options"] == ["collect_proof", "closed"] and "toll_receipt" in v["waiting"]["missing"]
    with pytest.raises(ValueError):
        a.decide(c["case_id"], "collect_proof", not_applicable=["invoice"])  # present, so it can't be "not applicable"
    v = a.decide(c["case_id"], "collect_proof", not_applicable=["weighbridge_slip"])
    assert v["outcome"] == "The CA asked for the missing proof."
    assert "not applicable: weighbridge_slip" in v["timeline"][-2]["summary"]


def test_refused_ims_save_goes_back_to_the_ca(portal, monkeypatch):
    a, cid, _ = to_ca(portal)
    real = portal.post
    monkeypatch.setattr(portal, "post", lambda url, **kw: httpx.Response(503, text="portal down")
                        if url.endswith("/ims/save") else real(url, **kw))
    v = a.decide(cid, "reject")
    assert v["waiting"]["type"] == "ca_decision" and v["outcome"] is None
    assert v["timeline"][-1]["kind"] == "ims.save_failed"


def test_approve_with_a_stale_hash_is_refused_before_anything_happens(portal):
    a, c = agent(portal), w1_case()
    a.open(c)
    with pytest.raises(ValueError, match="changed"):
        a.approve(c["case_id"], sha256="0" * 64)
    assert a.view(c["case_id"])["waiting"]["type"] == "approval"


@pytest.mark.parametrize("text,answer", [
    ("arrived", "arrived"), ("Yes, received yesterday", "arrived"), ("still coming", "still_coming"),
    ("not yet arrived", "still_coming"), ("never ordered", "never_ordered"), (demo.REPLIES["ta-IN"], "never_ordered"),
    ("let me ask Raju", "unclear"), ("ராஜு கிட்ட கேட்டு சொல்றேன்", "unclear")])
def test_offline_reading_of_typed_replies(text, answer):
    assert demo.offline_classify("q", text) == answer


def test_observed_dates_are_read_in_indian_time():
    from gstagent.agent.graph import ist_date
    assert ist_date("2026-11-30T20:00:00+00:00") == "01-12-2026"  # 1:30 am next day in India
    assert ist_date("2026-11-30T10:00:00+00:00") == "30-11-2026"


def test_translation_never_sees_a_figure(monkeypatch):
    sent = []

    def fake(content, schema, effort="medium"):
        sent.append(body := content[0]["text"].split("\n\n", 1)[1])
        return json.dumps({"text": "हिंदी " + body})

    monkeypatch.setattr(language, "ask_json", fake)
    en = "Chamundi Packaging invoice CP/7781 dated 01-10-2026 for ₹73,160 (Section 16(4)). Reply in GSTR-2B."
    assert language.translate(en, "hi-IN") == "हिंदी " + en
    assert not any(c.isdigit() for c in re.sub(r"\[\[(ID|N)\d+\]\]", "", sent[0]))


@pytest.mark.parametrize("bad", ["हिंदी [[N1]] [[N1]] [[N2]] [[N3]]",          # a figure repeated
                                 "हिंदी [[N2]] [[N3]]",                         # a figure dropped
                                 "हिंदी [[N1]] [[N2]] [[N3]] ₹5",                # a figure of its own
                                 "हिंदी [[N1]] [[N2]] [[N3]] पाँच लाख"])          # a scale word of its own
def test_translation_that_touches_a_figure_is_refused(monkeypatch, bad):
    monkeypatch.setattr(language, "ask_json", lambda c, s, effort="medium": json.dumps({"text": bad}))
    with pytest.raises(language.LLMError):
        language.translate("Invoice CP/7781 dated 01-10-2026 for ₹73,160", "hi-IN")


def test_a_translation_that_drops_the_amount_is_not_sent(portal):
    a, c = agent(portal, translate=lambda t, lang: "हिंदी " + t.replace(" for ₹73,160", "")), w1_case()
    c["facts"]["lang"] = "hi-IN"
    w = a.open(c)["waiting"]
    assert w["lang"] == "en-IN" and "changed a number" in w["note"]


@pytest.mark.parametrize("said,hint", [("half came, rest pending", "credit note for the rest"),
                                       ("we sent it back, damaged", "should issue a credit note"),
                                       ("that was for our other branch", "another branch")])
def test_part_returned_or_other_branch_goes_to_the_ca_with_what_it_means(portal, said, hint):
    a = Agent(portal, classify=demo.offline_classify, today=demo.TODAY, translate=demo.offline_translate)
    c = w1_case()
    a.open(c)
    a.approve(c["case_id"])
    w = a.answer(c["case_id"], said)["waiting"]
    assert w["type"] == "approval" and w["action"] == "ca_handoff" and hint in w["text"]


def test_no_recorded_translation_carries_a_third_script():
    for english, versions in demo.RECORDED.items():
        for lang, text in versions.items():
            lo, hi = language.SCRIPTS[lang]
            stray = [c for c in text if c not in english and not lo <= ord(c) <= hi
                     and (c.isalpha() and ord(c) > 0x024F or "　" <= c <= "〿" or "＀" <= c <= "￯")]
            assert not stray, (english[:60], lang, stray)


def bharath():  # the sample's two unreported bills from one supplier
    books = data.load_books()
    recs = data.portal_records_from_2b(data.load_json("gstr2b_102026.json"))
    todo = cases.from_matches(reconcile(books, recs, demo.RULES, cases.period_start("102026")), books, recs, "102026")
    return [c for c in todo if c["case_id"] in ("W2:B029", "W2:B030")]


def test_one_yes_sends_one_message_for_every_bill_of_a_supplier(portal):
    sent = []
    a = Agent(portal, today=demo.TODAY, translate=demo.offline_translate, deliver=lambda m: sent.append(m) or "test")
    first, second = bharath()
    a.open(first), a.open(second)
    a.approve(first["case_id"])
    assert len(sent) == 1 and "BE/6074" in sent[0]["text_en" if sent[0]["text_en"] else "text"]
    assert [a.view(c["case_id"])["waiting"]["type"] for c in (first, second)] == ["event", "event"]


def test_a_bill_that_turns_up_later_does_not_repeat_the_one_already_asked(portal):
    a = agent(portal)
    first, second = bharath()
    a.open({k: v for k, v in first.items() if k != "group"})  # the only bill known at the time
    w = a.open(second)["waiting"]
    text = w["text_en"] or w["text"]
    assert second["facts"]["invoice_no"] in text and first["facts"]["invoice_no"] not in text


def test_a_translation_that_fails_its_checks_is_asked_for_once_more(monkeypatch):
    from gstagent import language
    replies = ["बिल नहीं है", "[[N1]] बिल नहीं है"]  # the first dropped the invoice number
    monkeypatch.setattr(language, "ask_json", lambda c, s, effort="medium": json.dumps({"text": replies.pop(0)}))
    assert language.translate("CP/7781 bill is missing", "hi-IN") == "CP/7781 बिल नहीं है"
    assert not replies
