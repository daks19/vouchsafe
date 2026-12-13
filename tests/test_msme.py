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
    got = deadlines_api.msme([bill(accepted_on=date(2026, 10, 20), no_written_terms=True)], SUP, T)["rows"]
    assert [(r["pay_by"], r["late"], r["days_left"], r["amount"]) for r in got] == [("2026-11-04", True, -15, "1180")]


def test_paid_bills_credit_notes_and_suppliers_without_udyam_are_left_out():
    from gstagent.models import DocType
    books = [bill(paid_on=date(2026, 11, 1)), bill(inv="2", doc_type=DocType.CREDIT_NOTE), bill(g="29SDHCK2013S1ZF", inv="3")]
    assert deadlines_api.msme(books, SUP, T) == {"rows": [], "excluded": []}


def test_a_trader_is_named_once_with_the_reason():
    got = deadlines_api.msme([bill(TR, "Ganesh", "1"), bill(TR, "Ganesh", "2")], SUP, T)
    assert got["rows"] == [] and got["excluded"] == [
        {"supplier": "Ganesh", "why": "Pure trading is excluded here. Check mixed activities separately."}]



def test_invoice_alone_gives_no_late_flag_and_zero_balance_is_omitted():
    got = deadlines_api.msme([bill(), bill(inv="2", balance_due=Decimal(0))], SUP, T)["rows"]
    assert len(got) == 1 and got[0]["pay_by"] is None and got[0]["late"] is None
    assert "acceptance" in got[0]["reason"]


def test_payment_columns_survive_register_upload(tmp_path):
    from gstagent import data, uploads
    header = ",".join(data.BOOK_COLUMNS + data.PAYMENT_COLUMNS)
    row = f"{G},Chamundi,1,01-10-2026,1000,18,0,90,90,20-10-2026,0,no,,300"
    csv, _ = uploads.read_purchase_register((header + "\n" + row).encode())
    (tmp_path / "books.csv").write_text(csv)
    result = deadlines_api.msme(data.load_books(tmp_path), SUP, T)["rows"][0]
    assert result["pay_by"] == "2026-10-20" and result["balance_due"] == "300" and result["late"]


def test_demo_contains_both_confirmations_and_unknowns():
    from gstagent import data
    from gstagent.synth.generate import generate
    generated = {b["invoice_no"]: b for b in generate()["books.json"]}
    rows = deadlines_api.msme(data.SAMPLE.books(), data.SAMPLE.suppliers(), T)["rows"]
    by_no = {r["invoice_no"]: r for r in rows}
    for no, due in (("CP/9569", "2026-11-10"), ("KP/6505", "2026-11-26")):
        assert by_no[no]["pay_by"] == due
        assert by_no[no]["accepted_on"] == generated[no]["accepted_on"].isoformat()
    assert by_no["CP/5785"]["late"] is None


def test_upload_rejects_inconsistent_terms_and_payment_evidence():
    import pytest
    from gstagent import data, uploads
    header = ",".join(data.BOOK_COLUMNS + data.PAYMENT_COLUMNS)
    for suffix in ("-1,no,,", "15,yes,,", "15,no,01-11-2026,500", "15,no,,NaN"):
        row = f"{G},Chamundi,1,01-10-2026,1000,18,0,90,90,20-10-2026,{suffix}"
        with pytest.raises(uploads.UploadError):
            uploads.read_purchase_register((header + "\n" + row).encode())
