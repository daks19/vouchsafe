"""The e-invoice QR code: exact fields to check what the AI read.

Suppliers above the e-invoicing turnover limit report each B2B invoice to the government's Invoice Registration
Portal (IRP), which returns a signed QR code printed on the bill. The QR holds a signed token (JWT) whose `data` names
the seller and buyer GSTIN, the document number, type and date, the invoice total, the main HSN and the IRN.

Read here with zxing-cpp, no AI involved. Where the QR and the AI's read disagree, the bill is stopped; where the AI
left a field blank, the QR fills it. shortcut: the token's signature is not verified (that needs the IRP's public
key); a forged QR would pass this check, so the IRN should be verified on the e-invoice portal before relying on it.
PDFs are not scanned (rendering a PDF page needs another package); photos are.
"""

from __future__ import annotations

import base64
import binascii
import io
import json
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import zxingcpp
from PIL import Image, ImageOps, UnidentifiedImageError


@dataclass(frozen=True)
class EInvoice:
    seller_gstin: str
    buyer_gstin: str
    doc_no: str
    doc_type: str        # INV, CRN or DBN
    doc_date: date
    total: Decimal
    irn: str
    main_hsn: str = ""

    def as_json(self) -> dict:
        d = asdict(self)
        return {**d, "doc_date": self.doc_date.isoformat(), "total": str(self.total)}


def _b64(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def parse(text: str) -> EInvoice | None:
    """The QR's text -> its e-invoice fields, or None if it isn't an e-invoice QR (a UPI QR, a website, ...)."""
    parts = text.strip().split(".")
    if len(parts) != 3:
        return None
    try:
        payload = json.loads(_b64(parts[1]))
        d = payload.get("data", payload)
        d = json.loads(d) if isinstance(d, str) else d
        return EInvoice(
            seller_gstin=str(d["SellerGstin"]).strip().upper(), buyer_gstin=str(d["BuyerGstin"]).strip().upper(),
            doc_no=str(d["DocNo"]).strip(), doc_type=str(d.get("DocTyp", "INV")).strip().upper(),
            doc_date=datetime.strptime(str(d["DocDt"]).strip(), "%d/%m/%Y").date(),
            total=Decimal(str(d["TotInvVal"])), irn=str(d.get("Irn", "")), main_hsn=str(d.get("MainHsnCode", "")))
    except (ValueError, KeyError, TypeError, AttributeError, binascii.Error, InvalidOperation, UnicodeDecodeError):
        return None


def read(image: bytes, media_type: str = "image/png") -> EInvoice | None:
    """The e-invoice QR on a bill photo, if there is one that can be read. Never raises: no QR is the usual case."""
    if media_type == "application/pdf":
        return None
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(image))).convert("L")
    except (UnidentifiedImageError, OSError, ValueError):
        return None
    tries = [img]
    if max(img.size) > 2000:  # big phone photos: a smaller copy often reads better and faster
        small = img.copy()
        small.thumbnail((2000, 2000))
        tries.append(small)
    tries.append(ImageOps.autocontrast(img))  # dim or faded prints
    for im in tries:
        for code in zxingcpp.read_barcodes(im, formats=zxingcpp.BarcodeFormat.QRCode):
            if found := parse(code.text):
                return found
    return None


def make_token(fields: dict) -> str:
    """A QR text in the e-invoice shape (unsigned: for fictional test bills only)."""
    enc = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip("=")  # noqa: E731
    return f"{enc({'alg': 'RS256', 'typ': 'JWT'})}.{enc({'data': json.dumps(fields)})}.{enc('not-signed')}"
