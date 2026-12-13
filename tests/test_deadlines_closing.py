from datetime import date

from gstagent import deadlines_api, gstr3b

T = date(2026, 11, 19)


def test_a_qrmp_shop_has_two_quarter_end_returns_closing():
    rows = deadlines_api.closing("regular_qrmp", "29", T)
    assert [(r["form"], r["period"], r["due"], r["last_day"], r["days_left"]) for r in rows] == [
        ("GSTR-1 / IFF", "12-2023", "2024-01-13", "2027-01-13", 55),
        ("GSTR-3B", "12-2023", "2024-01-22", "2027-01-22", 64)]


def test_a_monthly_shop_has_six_in_order():
    rows = deadlines_api.closing("regular_monthly", "29", T)
    assert len(rows) == 6
    assert (rows[0]["form"], rows[0]["period"], rows[0]["last_day"], rows[0]["days_left"]) == ("GSTR-3B", "10-2023", "2026-11-20", 1)
    assert (rows[-1]["form"], rows[-1]["period"], rows[-1]["last_day"]) == ("GSTR-1 / IFF", "01-2024", "2027-02-11")


def test_composition_has_nothing_closing():
    assert deadlines_api.closing("composition", "29", T) == []


def test_gstr3b_draft_says_the_sales_lock():
    from fastapi.testclient import TestClient
    from gstagent import dashboard
    with TestClient(dashboard.make_app()) as c:
        money = c.get("/api/money").json()
    other = lambda p: {t["table"]: t["needs"] for t in gstr3b.draft(money, p)["other"]}
    assert "Verify editability" in other("102026")["3.1"]
    assert "Verify editability" in other("102025")["3.2"]
    assert "Table 3.2 values are locked" in other("112025")["3.2"]
    assert "GSTR-1A" in other("102026")["3.2"]
