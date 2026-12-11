"""The CA's Today page: what needs the CA across clients, the next GSTR-3B dates, the latest replies."""

import functools
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from fastapi.testclient import TestClient

from gstagent import dashboard, portfolio, today
from gstagent.mock_gstn.app import app as mock_app
from gstagent.workspaces import make_real_app


def demo():
    TestClient(mock_app).post("/mock-gstn/reset")
    return TestClient(dashboard.make_app(lang="ta-IN"))


def test_the_demo_morning_lists_the_live_shop_in_full_and_counts_the_others():
    t = demo().get("/api/today").json()
    assert len(t["needs_you"]) == 6 and all(x["client"] == "Sri Lakshmi Agro Traders" for x in t["needs_you"])
    w1 = next(x for x in t["needs_you"] if x["workflow"] == "W1")
    assert w1["supplier"] == "Chamundi Packaging" and w1["invoice_no"] == "CP/7781"
    assert Decimal(w1["amount"]) == Decimal("73160.00") and w1["amount_text"] == "₹73,160"  # from the facts
    assert w1["reason"].startswith("Approve the message to Manju") and w1["link"] == "#case/0/" + quote(w1["case_id"], safe="")
    w3 = next(x for x in t["needs_you"] if x["workflow"] == "W3")
    assert w3["amount"] is None and "cancelled from 01-07-2026" in w3["reason"]
    assert w1["action"] == "Review question" and w3["action"] in ("Review evidence",) and w1["period"] == "102026"
    assert len(t["counted_only"]) == 14 and all(c["sample"] for c in t["counted_only"])
    rows = portfolio.sample_clients("102026", date(2026, 11, 19))
    assert t["tiles"]["needs_you"] == 6 + sum(r["waiting"]["you"] for r in rows)
    assert t["tiles"]["waiting_shop"] == sum(r["waiting"]["shop"] for r in rows)
    assert t["tiles"]["due_this_week"] == 8 and t["replies"] == [] and t["as_of"]


def test_deadlines_are_the_next_three_gstr3b_dates_from_the_rule_card():
    d = demo().get("/api/today").json()["deadlines"]
    # 19 Nov: October's monthly GSTR-3B is due tomorrow (20 Nov), then November's, then December's
    assert [(x["date"], x["days_left"]) for x in d] == [("2026-11-20", 1), ("2026-12-20", 31), ("2027-01-20", 62)]
    assert "Kaveri Textiles" in d[1]["clients"] and "Sri Lakshmi Agro Traders" not in d[0]["clients"]
    assert all(x["links"] == {} or set(x["links"]) <= set(x["clients"]) for x in d)
    assert not any("Kaveri Textiles" in x["links"] for x in d)  # a counted-only fictional client has no pack to open


def test_a_shops_reply_shows_who_said_what_and_how_it_was_read():
    c = demo()
    w1 = next(x for x in c.get("/api/today").json()["needs_you"] if x["workflow"] == "W1")
    url = f"/api/cases/{quote(w1['case_id'], safe='')}"
    case = c.get(url).json()
    c.post(f"{url}/approve", json={"approve": True, "sha256": case["waiting"]["sha256"]})
    c.post(f"{url}/reply", json={"text": "Haan, maal aa gaya", "run": case["run"]})
    t = c.get("/api/today").json()
    r = t["replies"][0]
    assert r["from"].startswith("Manju") and r["role"] == "shop" and r["said"] == "Haan, maal aa gaya"
    assert r["how"].startswith("read as") and "_" not in r["how"] and r["client"] == "Sri Lakshmi Agro Traders" and r["at"]
    assert w1["case_id"] not in {x["case_id"] for x in t["needs_you"] if x["status"] == "waiting_reply"}


def test_a_supplier_message_is_listed_as_kept_not_read_by_ai():
    v = {"case_id": "W2:B1", "workflow": "W2", "facts": {"supplier": "Udupi Logistics"},
         "timeline": [{"at": "2026-11-26T05:00:00+00:00", "kind": "supplier.replied", "summary": "Udupi wrote: filed"}]}
    r = today.replies({"name": "A", "client_id": 7}, v, [])[0]
    assert r["role"] == "supplier" and "not read by AI" in r["how"] and r["link"] == "#case/7/W2%3AB1"


def test_a_reply_names_its_invoice_so_two_same_answers_are_told_apart():
    tl = [{"at": "2026-11-26T05:00:00+00:00", "kind": "shop.replied", "summary": "Never ordered"}]
    rows = [today.replies({"name": "A", "client_id": 7}, {"case_id": f"W1:X|{n}", "workflow": "W1", "timeline": tl,
                                                          "facts": {"supplier": "Chamundi Packaging", "invoice_no": n}}, [])[0]
            for n in ("CP/7781", "CP/7790")]
    assert [(r["supplier"], r["invoice_no"]) for r in rows] == [("Chamundi Packaging", "CP/7781"), ("Chamundi Packaging", "CP/7790")]


def test_real_mode_details_only_clients_already_opened(tmp_path):
    c = TestClient(make_real_app(tmp_path, functools.partial(dashboard.make_app)))
    assert c.get("/api/today").status_code == 401
    c.post("/api/auth/signup", json={"email": "a@ca.in", "name": "CA", "password": "longpass1"})
    sample = c.post("/api/clients/sample").json()
    t = c.get("/api/today").json()
    assert t["needs_you"] == [] and t["tiles"]["needs_you"] == 0  # not opened: nothing read, nothing counted
    assert [x["client_id"] for x in t["counted_only"]] == [sample["id"]]
    c.get(f"/api/w/{sample['id']}/cases")  # the CA opens it
    t = c.get("/api/today").json()
    assert len(t["needs_you"]) == 6 and t["counted_only"] == []
    assert all(x["link"].startswith(f"#case/{sample['id']}/") for x in t["needs_you"])


def test_today_says_how_many_decisions_can_be_opened_and_orders_by_money():
    t = demo().get("/api/today").json()
    assert t["openable"] == 6 and t["scope"] == {"clients": 15, "counted_only": 14}
    by_day = {}
    for x in t["needs_you"]:  # the same GSTR-3B date: the larger amount first
        by_day.setdefault(x["days_left"], []).append(Decimal(x["amount"] or 0))
    assert all(a == sorted(a, reverse=True) for a in by_day.values())


def test_a_reply_is_read_back_in_plain_words():
    v = {"case_id": "W1:X|A/1", "facts": {"to": "Rinku"}, "timeline": [
        {"kind": "shop.replied", "summary": "nahi mangaya", "at": "2026-11-26T10:00"},
        {"kind": "reply.understood", "summary": "never_ordered", "at": "2026-11-26T10:00"}]}
    assert today.replies({"name": "Ganga Stationers"}, v, [])[0]["how"] == "read as “never ordered”"
