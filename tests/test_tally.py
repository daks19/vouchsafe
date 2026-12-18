from datetime import date
from decimal import Decimal
from xml.etree import ElementTree

import pytest

from gstagent import data
from gstagent.models import BookEntry, DocType
from gstagent.tally import purchase_xml


def test_purchase_xml_quotes_balances_and_skips_notes():
    bill = BookEntry(id="sample-bill", supplier_gstin_raw=data.SAMPLE.profile.gstin,
                     supplier_name='Example & Sons <Tools> "Fixtures"\' Shop',
                     invoice_no="B/1", invoice_date=date(2026, 10, 9),
                     taxable_value=Decimal("100.00"), rate=Decimal("18"), igst=Decimal("18"))
    credit = bill.model_copy(update={"id": "credit", "doc_type": DocType.CREDIT_NOTE})
    debit = bill.model_copy(update={"id": "debit", "doc_type": DocType.DEBIT_NOTE})
    profile = data.SAMPLE.profile.model_copy(update={"trade_name": ""})

    xml, summary = purchase_xml([credit, bill, debit], profile, "102026")
    root = ElementTree.fromstring(xml)
    assert root.findtext("./HEADER/TALLYREQUEST") == "Import Data"
    assert root.findtext(".//SVCURRENTCOMPANY") == profile.legal_name
    assert "&amp;" in xml and "&lt;Tools&gt;" in xml and "&quot;Fixtures&quot;" in xml
    assert root.findtext(".//PARTYLEDGERNAME") == bill.supplier_name
    assert root.find(".//LEDGER").attrib["ACTION"] == "Create"
    assert root.find(".//LEDGER[@NAME='Input CGST']").findtext("PARENT") == "Duties & Taxes"
    voucher, = root.findall(".//VOUCHER")
    assert voucher.attrib == {"VCHTYPE": "Purchase", "ACTION": "Create"}
    assert voucher.findtext("DATE") == "20261009"
    assert voucher.findtext("VOUCHERNUMBER") == voucher.findtext("REFERENCE") == "B/1"
    rows = voucher.findall("ALLLEDGERENTRIES.LIST")
    assert [r.findtext("LEDGERNAME") for r in rows] == [bill.supplier_name, "Purchases", "Input IGST"]
    assert [r.findtext("AMOUNT") for r in rows] == ["118.00", "-100.00", "-18.00"]
    assert [r.findtext("ISDEEMEDPOSITIVE") for r in rows] == ["No", "Yes", "Yes"]
    assert summary == {"vouchers": 1, "skipped": [
        {"bill_id": "credit", "reason": "Credit note is not exported."},
        {"bill_id": "debit", "reason": "Debit note is not exported."},
    ]}
    assert purchase_xml([debit, credit, bill], profile, "102026") == (xml, summary)


@pytest.mark.parametrize("shop", [data.SAMPLE, data.Shop(data.DEFAULT_DIR / "clients" / "ganga-stationers")])
def test_sample_books_export_balanced_vouchers(shop):
    books = shop.books()
    xml, summary = purchase_xml(books, shop.profile, shop.period)
    vouchers = ElementTree.fromstring(xml).findall(".//VOUCHER")
    assert len(vouchers) == summary["vouchers"] == sum(b.doc_type == DocType.INVOICE for b in books)
    assert len(summary["skipped"]) == len(books) - len(vouchers)
    for voucher in vouchers:
        amounts = voucher.findall("./ALLLEDGERENTRIES.LIST/AMOUNT")
        assert sum(Decimal(amount.text) for amount in amounts) == 0
        assert all(len(amount.text.split(".")[1]) == 2 for amount in amounts)
