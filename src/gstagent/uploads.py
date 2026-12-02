"""Checks for the files a CA uploads. Each error is a short sentence that says what to fix, never a traceback."""
import json
from datetime import datetime

from .data import portal_records_from_2b


class UploadError(ValueError):
    """An uploaded file can't be used; the message says why, in plain words."""


def _month(period: str) -> str:
    """MMYYYY as 'October 2026'; anything else as it is."""
    try:
        return datetime.strptime(period, "%m%Y").strftime("%B %Y")
    except (TypeError, ValueError):
        return str(period)


def read_gstr2b(raw: bytes, gstin: str, period: str) -> dict:
    """The parsed GSTR-2B JSON, if it is the download for this GSTIN and period (MMYYYY); else UploadError."""
    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except ValueError:  # covers bad UTF-8 and bad JSON
        raise UploadError("This is not a JSON file. Download GSTR-2B from the GST portal as JSON and upload that.") from None
    data = doc.get("data") if isinstance(doc, dict) else None
    if not (isinstance(data, dict) and isinstance(data.get("docdata"), dict) and "gstin" in data and "rtnprd" in data):
        raise UploadError("This JSON file is not a GSTR-2B download from the GST portal.")
    if str(data["gstin"]).strip().upper() != gstin.strip().upper():
        raise UploadError(f"This GSTR-2B is for GSTIN {data['gstin']}, not for this client ({gstin}).")
    if str(data["rtnprd"]) != period:
        raise UploadError(f"This GSTR-2B is for {_month(data['rtnprd'])}, not {_month(period)}.")
    try:
        records = portal_records_from_2b(doc)
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError):  # missing field, bad date or amount
        raise UploadError("Some invoices in this GSTR-2B could not be read. Download it again from the GST portal.") from None
    if not records:
        raise UploadError(f"This GSTR-2B for {_month(period)} has no invoices in it.")
    return doc
