from datetime import date

from gstagent import suppliers_api
from gstagent.models import PortalRecord


def rec(ctin, inum, supprd="102026", fil=date(2026, 11, 11)):
    return PortalRecord(ctin=ctin, trdnm="X", inum=inum, dt=date(2026, 10, 5), val=1, txval=1, pos="29",
                        supfildt=fil, supprd=supprd)


def test_filing_lists_each_filing_once_and_passes_status_through():
    got = suppliers_api.filing([rec("G", "1"), rec("G", "2")], {"status": "Cancelled", "effective_from": "2026-07-01"})
    assert got == {"filed": [{"period": "10-2026", "on": "2026-11-11"}], "registration": "Cancelled",
                   "since": "2026-07-01", "simulated": True}


def test_filing_with_no_records():
    assert suppliers_api.filing([], {"status": "Active", "effective_from": None}) == {
        "filed": [], "registration": "Active", "since": None, "simulated": True}


def test_hold_counts_only_what_the_supplier_can_fix():
    def row(status, risk):
        return {"supplier": "S", "status": status, "at_risk": risk, "case_id": None, "reason": "",
                "books": {"date": "2026-10-05", "invoice_no": status, "tax": "1"}, "gstr2b": None}
    got = suppliers_api.page("S", [row("missing_in_2b", "100"), row("amount_mismatch", "50"), row("missing_in_books", "30")],
                             {}, {}, [], date(2026, 11, 19))
    assert got["hold"] == "150"


def test_check_all_puts_a_wrong_check_digit_first_then_cancelled_and_never_looks_up_a_wrong_one():
    good, cancelled = "29CHCFC7955B1Z0", "29SMBPN4622B1ZW"
    asked = []
    status = lambda g: asked.append(g) or ({"status": "Cancelled", "effective_from": "2026-07-01"} if g == cancelled
                                           else {"status": "Active", "effective_from": None})
    rows = suppliers_api.check_all({good: "Chamundi", cancelled: "Nandi", "29CHCFC7955B1Z1": "Typo Traders"},
                                   [rec(good, "1", fil=date(2026, 11, 11)), rec(good, "2", fil=date(2026, 12, 2))], status)
    assert [(r["supplier"], r["valid"], r["registration"]) for r in rows] == [
        ("Typo Traders", False, None), ("Nandi", True, "Cancelled"), ("Chamundi", True, "Active")]
    assert rows[1]["since"] == "2026-07-01" and rows[2]["filed_gstr1_on"] == "2026-12-02" and rows[0]["filed_gstr1_on"] is None
    assert "29CHCFC7955B1Z1" not in asked


def test_check_all_shows_a_misread_gstin_once_under_its_repaired_form():
    rows = suppliers_api.check_all({"33RNYCC6146O1ZN": "Coimbatore Pumps", "33RNYCC6146O12N": "Coimbatore Pumps"}, [],
                                   lambda g: {"status": "Active", "effective_from": None})
    assert [(r["gstin"], r["read_as"]) for r in rows] == [("33RNYCC6146O1ZN", "33RNYCC6146O12N")]
