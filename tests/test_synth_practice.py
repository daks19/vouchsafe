"""The sample practice's generator: one client per spec, and the sample shop it started from unchanged."""

import json

from gstagent import data
from gstagent.synth import generate

SAMPLE_FILES = ["profile.json", "suppliers.json", "books.json", "gstr2b_102026.json",
                "gstr1a_event.json", "ewb.json", "expected_matches.json"]


def test_seed_7_still_writes_the_sample_shop(tmp_path):
    generate.write(tmp_path, seed=7)
    for name in SAMPLE_FILES:
        assert json.loads((tmp_path / name).read_text()) == data.load_json(name), name


# ---- one client from a spec ------------------------------------------------------------------------------------

from decimal import Decimal  # noqa: E402

from gstagent.synth import practice  # noqa: E402

SPEC = {"slug": "kaveri-textiles", "trade_name": "Kaveri Textiles", "legal_name": "S. Murugan (proprietor)",
        "city": "Erode", "state_code": "33", "scheme": "regular_monthly", "language": "ta-IN",
        "receiver": "Selvi (receives goods at the shop)", "seed": 101, "clean": 8,
        "problems": ["portal_only", "not_filed_will_file", "amount_mismatch", "not_filed_will_file", "portal_only"]}
SPEC_W3 = {**SPEC, "slug": "kaveri-w3", "seed": 102, "problems": ["cancelled", "not_filed_silent"]}


def test_client_files_and_profile():
    files = practice.generate_client(SPEC)
    assert set(files) == {"profile.json", "suppliers.json", "books.json", "gstr2b_102026.json",
                          "gstr1a_event.json", "scenario.json", "expected_matches.json"}
    assert files["profile.json"]["gstin"][:2] == "33"
    assert files["profile.json"]["preferred_language"] == "ta-IN"
    assert files["scenario.json"]["today"] == "2026-11-26" and files["scenario.json"]["real"] is False


def test_same_spec_same_files():
    assert (json.dumps(practice.generate_client(SPEC), default=str)
            == json.dumps(practice.generate_client(SPEC), default=str))


def test_tax_heads_follow_supplier_state():
    files = practice.generate_client(SPEC)
    state = {s["gstin"]: s["state_code"] for s in files["suppliers.json"]}
    assert len(set(state.values())) > 1  # some suppliers are interstate
    for b in files["books.json"]:
        intra = state[b["supplier_gstin_raw"]] == "33"
        assert (Decimal(b["igst"]) == 0) == intra and Decimal(b["cgst"]) == Decimal(b["sgst"])


def test_cancelled_supplier_has_exposed_bills():
    files = practice.generate_client(SPEC_W3)
    ctin, since = files["scenario.json"]["cancelled"]
    assert any(b["supplier_gstin_raw"] == ctin and str(b["invoice_date"]) >= since for b in files["books.json"])


def test_write_client_writes_a_shop_folder(tmp_path):
    from gstagent.data import Shop
    shop = Shop(practice.write_client(SPEC, tmp_path))
    assert shop.profile.trade_name == "Kaveri Textiles" and shop.receiver.startswith("Selvi") and shop.ready()
