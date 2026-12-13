"""The MSME pay-by list: micro and small suppliers on Udyam, unpaid bills only, traders named and left out."""

from datetime import date
from decimal import Decimal

from gstagent import deadlines_api
from gstagent.models import BookEntry

T = date(2026, 11, 19)
G, TR = "29CHCFC7955B1Z0", "29RDLPS1950Q1Z5"
SUP = {G: {"udyam": "micro", "trader": False}, TR: {"udyam": "micro", "trader": True}, "29SDHCK2013S1ZF": {}}


def bill(g=G, name="Chamundi", inv="1", d=date(2026, 10, 20), **kw):
    return BookEntry(id=inv, supplier_gstin_raw=g, supplier_name=name, invoice_no=inv, invoice_date=d,
                     taxable_value=Decimal("1000"), rate=Decimal("18"), cgst=Decimal("90"), sgst=Decimal("90"), **kw)


def test_an_unpaid_micro_bill_gets_its_pay_by_date_and_is_late():
    got = deadlines_api.msme([bill()], SUP, T)["rows"]
    assert [(r["pay_by"], r["late"], r["days_left"], r["amount"]) for r in got] == [("2026-11-04", True, -15, "1180")]


def test_paid_bills_credit_notes_and_suppliers_without_udyam_are_left_out():
    from gstagent.models import DocType
    books = [bill(paid_on=date(2026, 11, 1)), bill(inv="2", doc_type=DocType.CREDIT_NOTE), bill(g="29SDHCK2013S1ZF", inv="3")]
    assert deadlines_api.msme(books, SUP, T) == {"rows": [], "excluded": []}


def test_a_trader_is_named_once_with_the_reason():
    got = deadlines_api.msme([bill(TR, "Ganesh", "1"), bill(TR, "Ganesh", "2")], SUP, T)
    assert got["rows"] == [] and got["excluded"] == [
        {"supplier": "Ganesh", "why": "A trader on Udyam gets priority-sector lending only, not the 45-day rule."}]

