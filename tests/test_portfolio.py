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
    assert mine["name"] == "Sri Lakshmi Agro Traders" and mine["cases"] == 8 and mine["waiting"]["you"] == 8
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
    board = c.get("/api/portfolio").json()
    rows = board["clients"]
    assert rows[0]["client_id"] == sample["id"] and rows[0]["cases"] == 8
    assert board["tiles"]["open_cases"] == sum(rows[0]["open_by_type"].values()) > 0
    assert board["tiles"]["not_opened"] == 0


def test_priority_follows_who_waits_and_the_due_date():
    def pri(st, scheme="regular_monthly", today=TODAY):
        return portfolio.row("A", st, scheme, "29", "102026", today)["priority"]
    assert pri(["waiting_ca"]) == "overdue"  # October's GSTR-3B was due on 20 Nov
    assert pri(["waiting_ca"], "regular_qrmp") == "needs_you"  # the quarter's return is due in January
    assert pri(["waiting_approval"], today=date(2026, 11, 15)) == "this_week"  # 5 days before the 20th
    assert pri(["waiting_supplier", "resolved"]) == "waiting" and pri(["resolved"]) == "clear"
    assert pri(None) == "unopened"


def test_the_board_counts_open_cases_per_type_and_clients_per_priority():
    rows = [portfolio.row("A", ["waiting_ca", "resolved", "waiting_supplier"], "regular_monthly", "29", "102026",
                          TODAY, ["W3", "W1", "W2"]),
            portfolio.row("B", ["waiting_reply"], "regular_qrmp", "29", "102026", TODAY, ["W1"]),
            portfolio.row("C", None, "regular_monthly", "29", "102026", TODAY)]
    b = portfolio.board(rows)
    assert {x["key"]: x["count"] for x in b["by_type"]} == {"W1": 1, "W2": 1, "W3": 1, "W4": 0}  # the resolved W1 isn't open
    assert {x["key"]: x["count"] for x in b["by_priority"]} == {"overdue": 1, "this_week": 0, "needs_you": 0,
                                                                  "waiting": 1, "clear": 0, "unopened": 1}
    assert b["tiles"] == {"clients": 3, "need_you": 1, "overdue": 1, "open_cases": 3, "not_opened": 1}


def test_the_demo_board_adds_up_to_its_clients():
    TestClient(mock_app).post("/mock-gstn/reset")
    p = TestClient(dashboard.make_app(lang="hi-IN")).get("/api/portfolio").json()
    assert sum(x["count"] for x in p["by_priority"]) == p["tiles"]["clients"] == len(p["clients"])
    assert sum(x["count"] for x in p["by_type"]) == p["tiles"]["open_cases"] > 0
    mine = next(r for r in p["clients"] if not r["sample"])
    assert sum(mine["open_by_type"].values()) == mine["cases"] - mine["resolved"]


def test_each_priority_says_why_and_only_open_clients_link():
    from datetime import date
    from gstagent import portfolio as pf
    today = date(2026, 11, 26)
    row = lambda name, st, period, wf=None: pf.row(name, st, "regular_monthly", "29", period, today, wf)
    over = row("A", ["waiting_approval", "waiting_reply"], "102026", ["W2", "W2"])
    assert (over["priority"], over["why"]) == ("overdue", "GSTR-3B was due 20-11-2026; 1 case needs you")
    week = row("W", ["waiting_approval", "waiting_ca"], "112026", ["W2", "W2"])  # due 20-12: 24 days
    assert (week["priority"], week["why"]) == ("needs_you", "2 cases need you")
    assert row("B", ["waiting_reply", "waiting_supplier"], "112026", ["W1", "W2"])["why"] == "2 cases wait on the shop or suppliers"
    assert row("C", ["resolved"], "112026", ["W1"])["why"] == "No open cases"
    assert row("D", None, "112026")["why"] == "Not opened since the server restarted"
    assert row("E", None, "112026")["link"] is None


def test_the_demo_portfolio_links_only_the_live_shop():
    from fastapi.testclient import TestClient
    from gstagent import dashboard
    rows = TestClient(dashboard.make_app()).get("/api/portfolio").json()["clients"]
    assert [r["link"] for r in rows if r["link"]] == ["#cases"] and all(r["why"] for r in rows)
