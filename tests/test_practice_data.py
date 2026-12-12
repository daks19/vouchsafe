"""Each generated client of the sample practice: the matcher finds exactly what was seeded, and each seeded problem
opens a case on the demo date."""

import json
from collections import Counter
from datetime import date

import pytest

from gstagent import data, gstin
from gstagent.agent.cases import credit_notes, from_matches, period_start
from gstagent.matcher import reconcile
from gstagent.models import MatchStatus
from gstagent.rules import RuleBook

RULES = RuleBook.load()
ROOT = data.DEFAULT_DIR
PRACTICE = json.loads((ROOT / "practice.json").read_text())
CLIENTS = [s for s in PRACTICE if "folder" not in s]
WORKFLOW = {"portal_only": "W1", "not_filed_will_file": "W2", "not_filed_silent": "W2", "amount_mismatch": "W2",
            "credit_note": "W4"}


def shop_of(spec) -> data.Shop:
    return data.Shop(ROOT / "clients" / spec["slug"])


def test_practice_has_15_clients_in_their_own_languages():
    assert len(PRACTICE) == 15 and PRACTICE[0]["folder"] == "."
    assert len({s["language"] for s in CLIENTS}) >= 10


@pytest.mark.parametrize("spec", CLIENTS, ids=lambda s: s["slug"])
def test_matcher_finds_every_seeded_problem(spec):
    shop = shop_of(spec)
    expected = data.load_json("expected_matches.json", shop.dir)
    results = reconcile(shop.books(), data.portal_records_from_2b(shop.gstr2b()), RULES, date(2026, 10, 1))
    by_id = {m.book_id: m for m in results if m.book_id}
    assert sorted(by_id) == sorted(expected["books"])
    for book_id, want in expected["books"].items():
        assert by_id[book_id].status.value == want["status"], f"{spec['slug']} {want['scenario']}: {by_id[book_id].reason}"
        if want["tier"]:
            assert by_id[book_id].tier == want["tier"]
    assert {m.portal_key for m in results if m.status == MatchStatus.MISSING_IN_BOOKS} == set(expected["portal_only"])


@pytest.mark.parametrize("spec", CLIENTS, ids=lambda s: s["slug"])
def test_cases_follow_the_spec(spec):
    shop = shop_of(spec)
    records = data.portal_records_from_2b(shop.gstr2b())
    ms = reconcile(shop.books(), records, RULES, period_start(shop.period))
    found = from_matches(ms, shop.books(), records, shop.period, shop=shop) + credit_notes(records, shop.books(),
                                                                                          shop.period, shop)
    workflows = Counter(c["workflow"] for c in found)
    assert workflows == Counter(WORKFLOW[k] for k in spec["problems"] if k != "cancelled")
    assert len(shop.cancellations) == spec["problems"].count("cancelled")
    assert shop.profile.preferred_language == spec["language"] and shop.today == date(2026, 11, 19)


def test_every_gstin_in_the_practice_is_valid_and_one_party():
    buyers = [data.load_profile(ROOT).gstin] + [shop_of(s).profile.gstin for s in CLIENTS]
    assert len(set(buyers)) == len(buyers)
    names: dict[str, set] = {}
    for d in [ROOT] + [ROOT / "clients" / s["slug"] for s in CLIENTS]:
        for sup in data.load_json("suppliers.json", d):
            names.setdefault(sup["gstin"], set()).add(sup["name"])
    assert all(len(n) == 1 for n in names.values())
    assert len({next(iter(n)) for n in names.values()}) == len(names)  # one GSTIN per supplier name
    assert not set(buyers) & set(names)
    assert all(gstin.check(g).valid for g in buyers + list(names))


@pytest.mark.parametrize("spec", CLIENTS, ids=lambda s: s["slug"])
def test_committed_folder_matches_the_generator(spec, tmp_path):
    from gstagent.synth import practice
    fresh = practice.write_client(spec, tmp_path)
    for f in fresh.iterdir():
        assert f.read_text() == (ROOT / "clients" / spec["slug"] / f.name).read_text(), \
            f"{spec['slug']}/{f.name}: run uv run python -m gstagent.synth.practice"


def test_a_cancelled_supplier_is_cancelled_in_every_client_that_buys_from_it():
    folders = [ROOT] + [ROOT / "clients" / s["slug"] for s in CLIENTS]
    shops = [data.Shop(d) for d in folders]
    cancelled = {g for s in shops for g, _ in s.cancellations}
    for s in shops:
        sellers = {b.supplier_gstin_raw for b in s.books()}
        assert sellers & cancelled <= {g for g, _ in s.cancellations}, s.dir.name
