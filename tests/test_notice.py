"""The notice reader: the model only reads; the heads, the reply date and the cover note come from Python and a rule card."""

import json
from datetime import date

import pytest

from gstagent import data, guard, llm, notice

T = date(2026, 11, 19)
PNG = notice.SAMPLES / "drc01c_sample.png"
REPLY = notice.SAMPLES / "drc01c_sample.reply.json"
PROFILE = data.load_profile()


def read(**changes):
    raw = json.loads(REPLY.read_text())
    for k, v in changes.items():
        raw[k]["value"] = v
    return notice.read_notice(b"", "image/png", call=lambda *_: json.dumps(raw))


def test_the_sample_is_read_and_checked():
    got = notice.check(read(), PROFILE, T)
    assert {"head": "Tax: CGST", "amount": "5418.25"} in got["heads"] and {"head": "Tax: SGST", "amount": "5418.25"} in got["heads"]
    assert got["total"] == "10836.50" and got["adds_up"] is True
    assert got["adds_up_text"] == "The heads add up to the printed total, ₹10,836.50."
    assert got["gstin_ok"] is True
    r = got["reply"]
    assert (r["reply_by"], r["days_left"], r["reply_in"]) == ("2026-11-19", 0, "Part B of DRC-01C")
    assert len(got["gather"]) == 3 and "₹10,836.50" in got["cover"]
    assert got["cover"].endswith("Nothing has been filed or paid.") and got["unclear"] == []


def test_the_cover_note_carries_only_figures_the_notice_printed():
    got = notice.check(read(), PROFILE, T)
    facts = [got["reference_no"], got["issued_on"][::-1], "-".join(reversed(got["issued_on"].split("-"))), got["period"],
             got["reply"]["what"], *got["gather"], *(h["amount"] for h in got["heads"]), got["total"], "10,836.50",
             "5,418.25", "0.00", got["form"]]
    assert guard.check(got["cover"], facts).ok


def test_heads_that_do_not_add_up_are_said_with_both_figures():
    got = notice.check(read(total="10900.00"), PROFILE, T)
    assert got["adds_up"] is False
    assert got["adds_up_text"] == "The heads add up to ₹10,836.50, but the notice prints ₹10,900. Check the notice before replying."


def test_an_unknown_form_gets_no_date_and_a_notice_for_another_gstin_is_flagged():
    got = notice.check(read(form="GSTR-3A", gstin="29AAJFH4821K1Z2"), PROFILE, T)
    assert got["reply"]["known_form"] is False and got["gstin_ok"] is False


def test_unread_fields_are_listed_not_guessed():
    got = notice.check(read(form=None, total=None), PROFILE, T)
    assert got["unclear"] == ["form", "total"] and got["adds_up"] is None
    assert got["reply"] == {"explanation": "The form or the date of the notice was not read clearly."}
    assert got["cover"].startswith("Reply to (not read) ZD2911260012345") and "Total: (not read)." in got["cover"]


def test_a_demand_notice_names_its_section():
    got = notice.check(read(form="DRC-01", fy_start_year="2024", reply_by=None), PROFILE, T)
    assert "Section 74A" in got["section"] and got["reply"]["reply_by"] is None


def test_only_the_sample_can_be_read_offline():
    assert json.loads(notice.replay_sample(PNG.read_bytes(), "image/png"))["form"]["value"] == "DRC-01C"
    with pytest.raises(llm.NoCredentials):
        notice.replay_sample(b"x", "image/png")


def test_notice_reader_shows_conflicting_evidence_without_overdue_badge():
    for stated in ["2026-11-01", "2026-11-26", "bad-date"]:
        r = notice.check(read(form="FORM GST DRC-01C", reply_by=stated), PROFILE, T)["reply"]
        assert r["known_form"] and r["review"] and r["days_left"] is None and r["reply_by"] is None
        if stated == "2026-11-26":
            assert (r["stated_by"], r["computed_by"]) == (stated, "2026-11-19")


def test_missing_service_and_unsupported_dates_do_not_guess_or_crash():
    for form in ["REG-17", "ASMT-10"]:
        r = notice.check(read(form=form), PROFILE, T)["reply"]
        assert r["review"] and r["reply_by"] is None
    assert notice.check(read(issued_on="2020-11-01"), PROFILE, T)["reply"]["review"]


def test_hearing_cannot_replace_the_reply_deadline():
    hearing = read(form="DRC-01", reply_by=None)
    hearing.hearing_on = notice.Read(value="2026-12-09", confidence=1)
    result = notice.check(hearing, PROFILE, T)
    assert result["hearing_on"] == "2026-12-09"
    assert result["reply"]["review"] and result["reply"]["reply_by"] is None
