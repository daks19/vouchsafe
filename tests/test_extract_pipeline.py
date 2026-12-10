"""Bill photo -> Claude fields -> validators -> matcher -> CA queue, offline (Claude replies replayed from fixtures)."""

import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gstagent import ca_queue, data, extract
from gstagent.ca_queue import process
from gstagent.extract import BillRead, ExtractionError, read_bill
from gstagent.rules import RuleBook
from gstagent.validate import image_hash, printed_date, validate

BILLS = Path(__file__).parent / "fixtures" / "bills"
RULES = RuleBook.load()
PROFILE = data.load_profile()


def png(name: str) -> bytes:
    return (BILLS / f"{name}.png").read_bytes()


def reply(name: str, **changes) -> dict:
    r = json.loads((BILLS / f"{name}.reply.json").read_text())
    for k, v in changes.items():
        r[k] = v if isinstance(v, dict) else {"value": v, "confidence": 0.95}
    return r


def replay(r: dict):
    return lambda *_: json.dumps(r)


def check(r: dict):
    read = read_bill(b"img", "image/png", replay(r))
    return validate(read, image_hash(b"img"), "IMG-test", PROFILE, RULES)


# --- extraction ------------------------------------------------------------------------------------

def test_schema_model_and_fields_agree():
    assert set(BillRead.model_fields) == set(extract.FIELDS) == set(extract.SCHEMA["required"])
    assert extract.SCHEMA["additionalProperties"] is False


def test_prompt_carries_no_gstin_or_pan():
    assert not re.search(r"\d{2}[A-Z]{5}\d{4}[A-Z]|[A-Z]{5}\d{4}[A-Z]", extract.PROMPT)


def test_read_bill_replays_recorded_reply():
    read = read_bill(png("nandi_missing_in_2b"), "image/png", replay(reply("nandi_missing_in_2b")))
    assert read.invoice_no.value == "NH/2291" and read.supplier_gstin.value == "29SMBPN4622B1ZW"
    assert all(0 <= r.confidence <= 1 for r in filter(None, read.__dict__.values()))


def test_reply_outside_schema_is_refused():
    with pytest.raises(ExtractionError):
        read_bill(b"img", "image/png", lambda *_: '{"invoice_no": "X"}')
    with pytest.raises(ExtractionError):
        read_bill(b"img", "image/png", lambda *_: "not json")


# --- validators ------------------------------------------------------------------------------------

def test_clean_bill_passes_every_check():
    c = check(reply("nandi_missing_in_2b"))
    assert c.resnap == [] and c.bill.taxable_value == Decimal("14500.00") and c.bill.image_hash


def test_null_field_blocks_and_asks_for_resnap():
    c = check(reply("nandi_missing_in_2b", taxable_value={"value": None, "confidence": 0.2}))
    assert c.bill is None and c.resnap[0].kind == "resnap" and "taxable_value" in c.resnap[0].detail["reason"]


def test_low_confidence_field_blocks():
    c = check(reply("nandi_missing_in_2b", invoice_no={"value": "NH/2291", "confidence": 0.4}))
    assert c.bill is None and "invoice_no" in c.resnap[0].detail["reason"]


def test_tax_not_matching_rate_blocks():
    c = check(reply("nandi_missing_in_2b", cgst="1350.00", sgst="1350.00", total="17200.00"))
    assert c.bill is None and [t.detail["check"] for t in c.resnap] == ["arithmetic"]
    assert "18% of ₹14,500 is ₹2,610" in c.resnap[0].detail["reason"]


def test_total_not_matching_blocks():
    c = check(reply("nandi_missing_in_2b", total="17010.00"))
    assert c.bill is None and "Total" in c.resnap[0].detail["reason"]


def test_wrong_split_cites_rule_card():
    c = check(reply("kaveri_wrong_split"))
    t = c.resnap[0]
    assert c.bill is None and t.detail["rule"] == "gst.tax_split@1"
    assert any("IGST Act 2017 s.8(1)" in x for x in t.detail["citations"])


def test_unreadable_gstin_asks_for_resnap_but_still_matches():
    c = check(reply("nandi_missing_in_2b", supplier_gstin="29SMBPN4622B1Z9"))
    assert c.bill is not None and [t.detail["check"] for t in c.resnap] == ["gstin"]


def test_ocr_z_slip_in_gstin_is_repaired_silently():
    c = check(reply("nandi_missing_in_2b", supplier_gstin="29SMBPN4622B12W"))
    assert c.bill is not None and c.resnap == []


# --- pipeline and CA queue -------------------------------------------------------------------------

def run(name: str, **changes):
    return process(png(name), "image/png", replay(reply(name, **changes)))


def test_bill_missing_in_2b_reaches_ca_queue_with_cited_rule():
    r = run("nandi_missing_in_2b")
    [q] = r.queue
    assert q.issue == "Supplier has not reported this bill" and q.rule == "itc.supplier_reported@2"
    assert q.itc_at_risk == Decimal("2610.00") and q.citations and "supplier" in q.recommended_action


def test_bill_matching_2b_leaves_queue_empty():
    r = run("chamundi_matches_2b")
    assert r.bill.invoice_no == "CP/7781" and r.queue == []


def test_wrong_split_never_reaches_matcher():
    r = run("kaveri_wrong_split")
    assert r.bill is None and [q.issue for q in r.queue] == ["Photo needs a re-snap"]


def test_post_reform_12_percent_flags_rate_review():
    r = run("nandi_missing_in_2b", rate="12", cgst="870.00", sgst="870.00", total="16240.00")
    assert {q.rule for q in r.queue} == {"itc.supplier_reported@2", "gst.rate_check@3"}


def test_bill_already_in_books_is_a_duplicate():
    b = data.load_books()[0]
    r = run("nandi_missing_in_2b", supplier_name=b.supplier_name, supplier_gstin=b.supplier_gstin_raw,
            invoice_no=b.invoice_no, invoice_date=b.invoice_date.isoformat(),
            invoice_date_printed=b.invoice_date.strftime("%d-%m-%Y"), taxable_value=str(b.taxable_value),
            cgst=str(b.cgst), sgst=str(b.sgst), total=str(b.taxable_value + b.tax))
    assert [q.issue for q in r.queue] == ["Same bill sent twice"]


def test_cli_prints_the_exception(capsys):
    rc = ca_queue.main([str(BILLS / "nandi_missing_in_2b.png"), "--replay", str(BILLS / "nandi_missing_in_2b.reply.json")])
    out = capsys.readouterr().out
    assert rc == 0 and "itc.supplier_reported@2" in out and "ITC at risk: ₹2,610" in out


# --- API -------------------------------------------------------------------------------------------

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(ca_queue, "CALL", replay(reply("nandi_missing_in_2b")))
    c = TestClient(ca_queue.app)
    c.post("/ca-queue/reset")
    return c


def test_api_returns_queue_and_is_labelled_simulated(client):
    r = client.post("/ca-queue/bills", content=png("nandi_missing_in_2b"), headers={"content-type": "image/png"})
    assert r.status_code == 200 and r.headers["X-Simulated"] == "true" and "SIMULATED" in r.json()["_simulated"]
    [q] = r.json()["queue"]
    assert q["rule"] == "itc.supplier_reported@2" and q["recommended_action"]
    assert len(client.get("/ca-queue").json()["items"]) == 1


def test_api_same_photo_twice_is_counted_once(client):
    img = png("nandi_missing_in_2b")
    client.post("/ca-queue/bills", content=img, headers={"content-type": "image/png"})
    second = client.post("/ca-queue/bills", content=img, headers={"content-type": "image/png"}).json()
    assert [q["issue"] for q in second["queue"]] == ["Same bill sent twice"]


def test_api_refuses_non_images(client):
    assert client.post("/ca-queue/bills", content=b"hi", headers={"content-type": "text/plain"}).status_code == 415


# --- the date as printed: Indian bills print the day first --------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("01/10/2026", date(2026, 10, 1)), ("1-10-2026", date(2026, 10, 1)), ("01.10.26", date(2026, 10, 1)),
    ("1-Oct-2026", date(2026, 10, 1)), ("01 October 2026", date(2026, 10, 1)), ("Oct 1, 2026", date(2026, 10, 1)),
    ("2026-10-01", date(2026, 10, 1)), ("27/10/2026", date(2026, 10, 27)),
    ("31/02/2026", None), ("10/2026", None), ("", None), ("tomorrow", None),
])
def test_printed_date_is_read_day_first(text, expected):
    assert printed_date(text) == expected


def test_date_read_month_first_is_caught_before_anyone_is_chased():
    # what Groq did on 27 Nov: the bill says 01/10/2026, the model returned 10 January
    c = check(reply("nandi_missing_in_2b", invoice_date="2026-01-10", invoice_date_printed="01/10/2026"))
    t = c.resnap[0]
    assert c.bill is None and t.detail["check"] == "date" and t.detail["blocks_matching"]
    assert "'01/10/2026'" in t.detail["reason"] and "01-10-2026" in t.detail["reason"] and "10-01-2026" in t.detail["reason"]
    assert "confirm the invoice date" in t.detail["action"]


def test_printed_date_that_agrees_passes():
    c = check(reply("nandi_missing_in_2b", invoice_date_printed="27/10/2026"))
    assert c.resnap == [] and c.bill.invoice_date == date(2026, 10, 27)


def test_unreadable_printed_date_adds_no_check():
    c = check(reply("nandi_missing_in_2b", invoice_date_printed="27th Oct"))
    assert c.resnap == []


def test_prompt_asks_for_the_date_exactly_as_printed():
    assert "exactly as printed" in extract.FIELDS["invoice_date_printed"]


def test_a_bill_in_another_gstin_is_stopped():
    c = check(reply("nandi_missing_in_2b", buyer_gstin="29SMBPN4622B1ZW"))  # a valid GSTIN, but not this shop's
    assert c.bill is None and c.resnap[0].detail["check"] == "buyer"


def test_a_bill_with_two_rates_passes_when_the_tax_fits_between_them():
    r = reply("nandi_missing_in_2b", rate={"value": None, "confidence": 0.3}, rates="5, 18%")
    c = check(r)  # ₹14,500 at 18% is ₹2,610, within 5%-18%
    assert c.resnap == [] and c.bill.rate == Decimal("18")
    c = check({**r, "cgst": {"value": "2000.00", "confidence": 0.95}, "sgst": {"value": "2000.00", "confidence": 0.95}})
    assert c.bill is None and "between" in c.resnap[0].detail["reason"]


def test_freight_or_round_off_after_tax_is_allowed_in_the_total():
    total = Decimal(reply("nandi_missing_in_2b")["total"]["value"])
    assert check(reply("nandi_missing_in_2b", total=str(total + 250), other_charges="250")).resnap == []
    assert check(reply("nandi_missing_in_2b", total=str(total + 250))).bill is None  # unexplained: still stopped
