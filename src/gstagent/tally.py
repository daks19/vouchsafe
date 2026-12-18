"""Build an offline Tally purchase import file from the client's books."""

from decimal import Decimal
from xml.etree.ElementTree import Element, SubElement, tostring

from gstagent.models import BookEntry, DocType, TaxpayerProfile

PURCHASES = "Purchases"
INPUT_CGST = "Input CGST"
INPUT_SGST = "Input SGST"
INPUT_IGST = "Input IGST"
TAX_LEDGERS = {
    "cgst": (INPUT_CGST, "Central Tax"),
    "sgst": (INPUT_SGST, "State Tax"),
    "igst": (INPUT_IGST, "Integrated Tax"),
}
PAISE = Decimal("0.01")


def fields(parent: Element, values: dict[str, str]) -> None:
    for tag, value in values.items():
        SubElement(parent, tag).text = value


def ledger(request: Element, name: str, group: str) -> Element:
    message = SubElement(request, "TALLYMESSAGE")
    master = SubElement(message, "LEDGER", NAME=name, ACTION="Create")
    fields(master, {"NAME": name, "PARENT": group})
    return master


def entry(voucher: Element, name: str, amount: Decimal, party: bool = False) -> Element:
    row = SubElement(voucher, "ALLLEDGERENTRIES.LIST")
    fields(row, {"LEDGERNAME": name, "ISDEEMEDPOSITIVE": "No" if party else "Yes",
                 "ISPARTYLEDGER": "Yes" if party else "No", "AMOUNT": f"{amount:.2f}"})
    return row


def purchase_xml(books: list[BookEntry], profile: TaxpayerProfile, period: str) -> tuple[str, dict]:
    """Export the supplied book snapshot. Its caller owns the selected return period."""
    envelope = Element("ENVELOPE")
    fields(SubElement(envelope, "HEADER"), {"TALLYREQUEST": "Import Data"})
    payload = SubElement(SubElement(envelope, "BODY"), "IMPORTDATA")
    description = SubElement(payload, "REQUESTDESC")
    fields(description, {"REPORTNAME": "Vouchers"})
    fields(SubElement(description, "STATICVARIABLES"),
           {"SVCURRENTCOMPANY": profile.trade_name or profile.legal_name})
    request = SubElement(payload, "REQUESTDATA")

    invoices, skipped = [], []
    for bill in sorted(books, key=lambda b: (b.invoice_date, b.invoice_no, b.id)):
        if bill.doc_type == DocType.INVOICE:
            invoices.append(bill)
        else:
            kind = "Credit note" if bill.doc_type == DocType.CREDIT_NOTE else "Debit note"
            skipped.append({"bill_id": bill.id, "reason": f"{kind} is not exported."})

    if invoices:
        ledger(request, PURCHASES, "Purchase Accounts")
        for name, head in TAX_LEDGERS.values():
            master = ledger(request, name, "Duties & Taxes")
            fields(master, {"TAXTYPE": "GST", "GSTDUTYHEAD": head})
        suppliers = {}
        for bill in invoices:
            suppliers.setdefault(bill.supplier_name, bill.supplier_gstin_raw)
        for name, gstin in sorted(suppliers.items()):
            master = ledger(request, name, "Sundry Creditors")
            fields(master, {"PARTYGSTIN": gstin, "ISBILLWISEON": "Yes"})

    for bill in invoices:
        taxable = bill.taxable_value.quantize(PAISE)
        taxes = {name: getattr(bill, key).quantize(PAISE) for key, (name, _) in TAX_LEDGERS.items()}
        total = taxable + sum(taxes.values(), Decimal("0"))
        message = SubElement(request, "TALLYMESSAGE")
        voucher = SubElement(message, "VOUCHER", VCHTYPE="Purchase", ACTION="Create")
        fields(voucher, {
            "DATE": bill.invoice_date.strftime("%Y%m%d"), "VOUCHERTYPENAME": "Purchase",
            "VOUCHERNUMBER": bill.invoice_no, "REFERENCE": bill.invoice_no,
            "PARTYLEDGERNAME": bill.supplier_name, "PARTYGSTIN": bill.supplier_gstin_raw,
            "PERSISTEDVIEW": "Accounting Voucher View", "ISINVOICE": "No",
            "NARRATION": "Imported from Vouchsafe, check before posting",
        })
        party = entry(voucher, bill.supplier_name, total, party=True)
        fields(SubElement(party, "BILLALLOCATIONS.LIST"),
               {"NAME": bill.invoice_no, "BILLTYPE": "New Ref", "AMOUNT": f"{total:.2f}"})
        entry(voucher, PURCHASES, -taxable)
        for name, amount in taxes.items():
            if amount:
                entry(voucher, name, -amount)

    return tostring(envelope, encoding="unicode", xml_declaration=True), {"vouchers": len(invoices), "skipped": skipped}
