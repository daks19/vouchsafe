"""A credit note (W4) asks the owner: that question and the owner's answer count everywhere replies are counted."""

from decimal import Decimal

from gstagent import conversations_api, impact, today

AT = "2026-11-26T05:00:00+00:00"
W4 = {"case_id": "W4:X|CN/1", "workflow": "W4", "facts": {"to": "Owner (Ganga Stationers)", "supplier": "Udupi Logistics",
                                                          "invoice_no": "CN/1"},
      "outbox": [{"to": "Owner (Ganga Stationers)", "lang": "hi-IN", "text": "Was it a discount?"}],
      "timeline": [{"at": AT, "kind": "owner.messaged", "summary": "sent"},
                   {"at": AT, "kind": "owner.replied", "summary": "discount tha"},
                   {"at": AT, "kind": "reply.understood", "summary": "discount"}]}


def test_conversations_list_the_owners_question_and_answer():
    got = conversations_api.messages({W4["case_id"]: W4}, {W4["case_id"]: ("Owner (Ganga Stationers)", "hi-IN")})
    assert sorted((m["direction"], m["text"]) for m in got) == [("reply", "discount tha"), ("sent", "Was it a discount?")]


def test_today_lists_the_owners_answer_read_in_plain_words():
    r = today.replies({"name": "Ganga Stationers", "client_id": 3}, W4, [])
    assert len(r) == 1 and r[0]["role"] == "owner" and r[0]["how"] == "read as “a discount”"


def test_today_says_what_a_credit_note_case_needs():
    asking = {**W4, "timeline": []}
    assert today.action(asking, "waiting_approval") == "Review owner question"
    assert today.action(W4, "waiting_approval") == "Decide the credit note"
    assert today.action(W4, "waiting_ca") == "Decide the credit note"


def test_impact_counts_the_owners_answer_and_names_credit_notes_in_the_breakdown():
    zero = {"gst": Decimal(0), "bills": 0}
    money = {"ready": zero, "at_stake_parts": {"held": zero, "portal_only": zero}, "at_stake": Decimal(0), "stake_by_case": {}}
    w1 = {"case_id": "W1:X|A/1", "workflow": "W1", "facts": {}, "outbox": [], "timeline": []}
    rows = {r["label"]: r for r in impact.build("102026", False, [], money, [W4, w1], {}, {})["rows"]}
    assert rows["Replies read"]["value"] == "1"
    assert "1 supplier's credit note" in rows["Follow-ups opened"]["method"]
    assert "1 on the portal, no bill" in rows["Follow-ups opened"]["method"]
