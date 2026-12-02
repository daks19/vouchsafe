import copy
import json
from decimal import Decimal
from pathlib import Path

import pytest

from gstagent.data import portal_records_from_2b
from gstagent.uploads import UploadError, read_gstr2b

SAMPLE = json.loads((Path(__file__).parent.parent / "data/synthetic/gstr2b_102026.json").read_text())
GSTIN, PERIOD = SAMPLE["data"]["gstin"], SAMPLE["data"]["rtnprd"]


def raw(doc) -> bytes:
    return json.dumps(doc).encode()


def error(data: bytes, gstin: str = GSTIN, period: str = PERIOD) -> str:
    with pytest.raises(UploadError) as e:
        read_gstr2b(data, gstin, period)
    return str(e.value)


def test_the_sample_2b_is_read():
    doc = read_gstr2b(raw(SAMPLE), GSTIN, PERIOD)
    assert len(portal_records_from_2b(doc)) == len(portal_records_from_2b(SAMPLE)) > 0


def test_a_utf8_bom_and_lower_case_gstin_are_fine():
    assert read_gstr2b(b"\xef\xbb\xbf" + raw(SAMPLE), GSTIN.lower(), PERIOD)


def test_amounts_in_per_rate_items_are_read_too():
    doc = copy.deepcopy(SAMPLE)
    inv = doc["data"]["docdata"]["b2b"][0]["inv"][0]
    amounts = {k: inv.pop(k) for k in ("txval", "igst", "cgst", "sgst")}
    inv["items"] = [{"rt": 18, **amounts}]
    recs = portal_records_from_2b(read_gstr2b(raw(doc), GSTIN, PERIOD))
    first = next(r for r in recs if r.inum == inv["inum"])
    assert first.txval == Decimal(amounts["txval"]) and first.cgst == Decimal(amounts["cgst"])


@pytest.mark.parametrize("data", [b"not json at all", b"\x89PNG\r\n\x1a\n\x00\x00", b"supplier_gstin,invoice_no\n"])
def test_a_file_that_is_not_json(data):
    assert "not a JSON file" in error(data)


@pytest.mark.parametrize("doc", [[1, 2], {"foo": 1}, {"data": {"gstin": GSTIN}}, {"data": {"gstin": GSTIN, "rtnprd": PERIOD}}])
def test_json_that_is_not_a_gstr2b(doc):
    assert "not a GSTR-2B download" in error(raw(doc))


def test_wrong_gstin_says_which_one_it_is_for():
    msg = error(raw(SAMPLE), gstin="29AAAAA0000A1Z5")
    assert GSTIN in msg and "29AAAAA0000A1Z5" in msg


def test_wrong_period_names_both_months():
    assert error(raw(SAMPLE), period="112026") == "This GSTR-2B is for October 2026, not November 2026."


def test_no_invoices_in_it():
    doc = copy.deepcopy(SAMPLE)
    doc["data"]["docdata"] = {"b2b": [], "cdnr": []}
    assert "no invoices" in error(raw(doc))


@pytest.mark.parametrize("change", [
    lambda inv: inv.pop("dt"),                      # a missing field
    lambda inv: inv.update(dt="31-02-2026"),        # not a real date
    lambda inv: inv.update(val="twelve hundred"),   # not an amount
])
def test_an_invoice_that_does_not_parse(change):
    doc = copy.deepcopy(SAMPLE)
    change(doc["data"]["docdata"]["b2b"][0]["inv"][0])
    assert "could not be read" in error(raw(doc))
