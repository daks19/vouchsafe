"""The CA's client list: GSTR-3B dates from the rule card, who each client waits on, needing-you-first order."""

import functools
from datetime import date

from fastapi.testclient import TestClient

from gstagent import dashboard, portfolio
from gstagent.mock_gstn.app import app as mock_app
from gstagent.workspaces import make_real_app

TODAY = date(2026, 11, 26)


def test_gstr3b_dates_come_from_the_filing_calendar():
    assert portfolio.gstr3b_due("regular_monthly", "29", "102026") == date(2026, 11, 20)
    # QRMP: October's credit is in the quarter's GSTR-3B, due on the 22nd or 24th by state group
    assert portfolio.gstr3b_due("regular_qrmp", "29", "102026") == date(2027, 1, 22)
    assert portfolio.gstr3b_due("regular_qrmp", "09", "102026") == date(2027, 1, 24)


def test_a_row_counts_who_each_case_waits_on():
    r = portfolio.row("A", ["waiting_approval", "waiting_ca", "needs_retry", "waiting_reply", "waiting_supplier",
                            "resolved", "declined"], "regular_monthly", "29", "102026", TODAY)
    assert r["waiting"] == {"you": 3, "shop": 1, "supplier": 1} and r["resolved"] == 2 and r["cases"] == 7
    assert r["gstr3b_due"] == "2026-11-20" and r["days_left"] == -6
    unopened = portfolio.row("B", None, "regular_monthly", "29", "102026", TODAY)
    assert unopened["waiting"] is None and unopened["cases"] is None  # nothing guessed


def test_clients_needing_you_come_first_then_the_nearest_deadline():
    rows = [portfolio.row("quiet", ["resolved"], "regular_monthly", "29", "102026", TODAY),
            portfolio.row("late QRMP", ["waiting_ca"], "regular_qrmp", "29", "102026", TODAY),
            portfolio.row("soon", ["waiting_approval"], "regular_monthly", "29", "102026", TODAY),
            portfolio.row("unopened", None, "regular_monthly", "29", "102026", TODAY)]
    assert [r["name"] for r in portfolio.ranked(rows)] == ["soon", "late QRMP", "quiet", "unopened"]


def test_the_demo_lists_the_live_sample_shop_with_fictional_clients():
    TestClient(mock_app).post("/mock-gstn/reset")
    c = TestClient(dashboard.make_app(lang="ta-IN"))
    p = c.get("/api/portfolio").json()
    names = [r["name"] for r in p["clients"]]
    assert len(names) == 15 and len(set(names)) == 15
    mine = next(r for r in p["clients"] if not r["sample"])
    assert mine["name"] == "Sri Lakshmi Agro Traders" and mine["cases"] == 6 and mine["waiting"]["you"] == 6
    assert all(r["gstr3b_due"] for r in p["clients"])
    assert {r["lang"] for r in p["clients"]} >= {"ta-IN", "hi-IN", "te-IN", "bn-IN"}  # many languages, not one


def test_real_mode_lists_a_cas_clients_without_opening_them(tmp_path):
    app = make_real_app(tmp_path, functools.partial(dashboard.make_app))
    c = TestClient(app)
    assert c.get("/api/portfolio").status_code == 401
    c.post("/api/auth/signup", json={"email": "a@ca.in", "name": "CA", "password": "longpass1"})
    sample = c.post("/api/clients/sample").json()
    rows = c.get("/api/portfolio").json()["clients"]
    assert len(rows) == 1 and rows[0]["waiting"] is None  # not opened yet: no counts, no workspace built
    c.get(f"/api/w/{sample['id']}/cases")  # the CA opens it
    rows = c.get("/api/portfolio").json()["clients"]
    assert rows[0]["client_id"] == sample["id"] and rows[0]["cases"] == 6
