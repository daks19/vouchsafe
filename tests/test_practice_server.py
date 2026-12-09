"""The sample practice served: each client starts mid-month, each visitor gets their own copy."""

import json

import pytest
from fastapi.testclient import TestClient

from gstagent import data, practice
from gstagent.dashboard import make_app
from gstagent.mock_gstn.app import make_portal

PRACTICE = json.loads((data.DEFAULT_DIR / "practice.json").read_text())
CLIENTS = [s for s in PRACTICE if "folder" not in s]
ALLOWED = {"new": {"waiting_approval"}, "asked": {"waiting_reply", "waiting_supplier", "waiting_ca"},
           "with_ca": {"waiting_ca", "resolved"}, "resolved": {"resolved"}, "declined": {"declined"}}


def workspace(spec) -> tuple[TestClient, str]:
    shop = data.Shop(data.DEFAULT_DIR / "clients" / spec["slug"])
    lang = shop.profile.preferred_language
    return TestClient(make_app(lang=lang, shop=shop, portal_app=make_portal(shop))), lang


def statuses(ws: TestClient) -> dict[str, str]:
    return {r["case_id"]: r["status"] for r in ws.get("/api/cases").json()["cases"]}


@pytest.mark.parametrize("spec", CLIENTS, ids=lambda s: s["slug"])
def test_start_up_reaches_each_target(spec):
    ws, lang = workspace(spec)
    plan = practice.targets(spec, list(statuses(ws)))
    practice.start_up(ws, spec, lang)
    got = statuses(ws)
    assert sorted(plan) == sorted(got)
    for cid, start in plan.items():
        assert got[cid] in ALLOWED[start], f"{spec['slug']} {cid}: {start} gave {got[cid]}"


def test_will_file_supplier_files_on_day_one():
    spec = next(s for s in CLIENTS if "not_filed_will_file" in s["problems"])
    ws, lang = workspace(spec)
    ctin = data.load_json("gstr1a_event.json", data.DEFAULT_DIR / "clients" / spec["slug"])["ctin"]
    run = ws.get("/api/cases").json()["run"]
    cid = next(c for c in statuses(ws) if c.startswith("W2:") and ws.get(f"/api/cases/{c}").json()["facts"]["ctin"] == ctin)
    w = ws.get(f"/api/cases/{cid}").json()["waiting"]
    ws.post(f"/api/cases/{cid}/approve", json={"approve": True, "sha256": w["sha256"]})
    ws.post(f"/api/cases/{cid}/day", json={"run": run})
    assert statuses(ws)[cid] != "waiting_supplier"
