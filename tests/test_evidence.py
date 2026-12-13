import json
import shutil

from fastapi.testclient import TestClient

from gstagent import data, dashboard, evidence
from gstagent.mock_gstn.app import app as mock_app


def test_the_sample_shop_finds_every_planted_answer():
    got = evidence.matching(data.SAMPLE)
    assert got["checked"] == 41 and got["right"] == 41 and got["misses"] == []


def copy(tmp_path):
    d = tmp_path / "shop"
    shutil.copytree(data.DEFAULT_DIR, d, ignore=shutil.ignore_patterns("clients"))
    (d / "scenario.json").write_text(json.dumps({"period": "102026", "receiver": data.SAMPLE.receiver}))
    return d


def test_a_changed_answer_is_a_miss(tmp_path):
    d = copy(tmp_path)
    f = d / "expected_matches.json"
    w = json.loads(f.read_text())
    got = w["books"]["B001"]["status"]
    w["books"]["B001"]["status"] = "missing_in_2b"
    f.write_text(json.dumps(w))
    r = evidence.matching(data.Shop(d))
    assert r["right"] == r["checked"] - 1
    assert r["misses"] == [{"item": "B001", "expected": "missing_in_2b", "got": got, "scenario": w["books"]["B001"]["scenario"]}]


def test_no_planted_answers_says_so(tmp_path):
    d = copy(tmp_path)
    (d / "expected_matches.json").unlink()
    r = evidence.matching(data.Shop(d))
    assert r["checked"] == 0 and r["note"] == evidence.NONE


def test_the_evidence_route():
    TestClient(mock_app).post("/mock-gstn/reset")
    got = TestClient(dashboard.make_app(lang="en-IN")).get("/api/evidence").json()
    assert {"matching", "cards", "accuracy", "real_or_not"} <= set(got) and got["matching"]["checked"] == 41
