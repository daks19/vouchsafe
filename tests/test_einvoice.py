"""The e-invoice QR: read from the photo without any AI; it fills blanks and stops a bill the AI read differently."""

import io
import json
from datetime import date
from decimal import Decimal

from gstagent import ca_queue, einvoice
from gstagent.synth.bill_images import BILLS, render

NANDI = next(b for b in BILLS if b["name"] == "nandi_missing_in_2b")
REPLY = json.loads((ca_queue.Path(__file__).parent / "fixtures" / "bills" / "nandi_missing_in_2b.reply.json").read_text()) \
    if hasattr(ca_queue, "Path") else None
FIELDS = {"SellerGstin": "29SMBPN4622B1ZW", "BuyerGstin": "29KEMPR1791C1ZW", "DocNo": "NH/2291", "DocTyp": "INV",
          "DocDt": "27/10/2026", "TotInvVal": 17110, "ItemCnt": 2, "MainHsnCode": "8302", "Irn": "a" * 64,
          "IrnDt": "2026-10-27 11:02:00"}


def photo(fields=FIELDS, blur=0.7) -> bytes:
    buf = io.BytesIO()
    render({**NANDI, "qr": einvoice.make_token(fields), "irn": fields["Irn"], "blur": blur}).save(buf, "PNG")
    return buf.getvalue()


def reply(**changes) -> str:
    from pathlib import Path
    r = json.loads((Path(__file__).parent / "fixtures" / "bills" / "nandi_missing_in_2b.reply.json").read_text())
    for k, v in changes.items():
        r[k] = {"value": v, "confidence": 0.95 if v is not None else 0.1}
    return json.dumps(r)


def test_parse_reads_the_signed_token_and_ignores_other_qr_codes():
    e = einvoice.parse(einvoice.make_token(FIELDS))
    assert e.seller_gstin == "29SMBPN4622B1ZW" and e.doc_date == date(2026, 10, 27) and e.total == Decimal("17110")
    assert einvoice.parse("upi://pay?pa=shop@bank") is None and einvoice.parse("a.b.c") is None


def test_the_qr_is_found_on_a_bill_photo():
    e = einvoice.read(photo())
    assert e and e.doc_no == "NH/2291" and e.irn == "a" * 64
    assert einvoice.read(b"not an image") is None and einvoice.read(photo(), "application/pdf") is None


def test_a_bill_whose_qr_agrees_is_confirmed():
    r = ca_queue.process(photo(), "image/png", call=lambda *_: reply())
    assert r.bill and set(r.einvoice["confirmed"]) >= {"supplier_gstin", "invoice_no", "invoice_date", "total"}
    assert r.einvoice["differs"] == [] and r.einvoice["signature_checked"] is False


def test_the_qr_fills_what_the_ai_left_blank():
    r = ca_queue.process(photo(), "image/png", call=lambda *_: reply(invoice_no=None, supplier_gstin=None))
    assert r.bill and r.bill.invoice_no == "NH/2291" and r.bill.supplier_gstin_raw == "29SMBPN4622B1ZW"
    assert set(r.einvoice["filled"]) == {"invoice_no", "supplier_gstin"}


def test_a_misread_the_qr_contradicts_is_stopped():
    r = ca_queue.process(photo(), "image/png", call=lambda *_: reply(invoice_no="NH/2201", invoice_date="2026-10-21"))
    assert r.bill is None and r.queue[0].rule == "validator.einvoice"
    assert "the QR says NH/2291, the photo was read as NH/2201" in r.queue[0].reason


def test_a_bill_without_a_qr_is_checked_as_before():
    buf = io.BytesIO()
    render(NANDI).save(buf, "PNG")
    r = ca_queue.process(buf.getvalue(), "image/png", call=lambda *_: reply())
    assert r.bill and r.einvoice is None
