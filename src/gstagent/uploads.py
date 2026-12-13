"""Checks on the files a CA uploads for a client: the GSTR-2B JSON from the GST portal and the purchase register
CSV from their books. A bad file gets a plain sentence saying what to fix, never a crash.
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from xml.etree import ElementTree
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from gstagent import data

MAX_ERRORS = 8  # list the first few row problems, not hundreds
# Other names accounting software uses for the same columns (Tally, Busy, Excel registers), lower case.
ALIASES = {
    "supplier_gstin": ("gstin/uin", "gstin", "party gstin", "supplier gstin", "gstin of supplier"),
    "supplier_name": ("party name", "particulars", "supplier name", "supplier", "trade name"),
    "invoice_no": ("supplier invoice no", "supplier invoice no.", "invoice no", "invoice no.", "invoice number",
                   "bill no", "bill no."),
    "invoice_date": ("invoice date", "supplier invoice date", "bill date", "date"),
    "taxable_value": ("taxable value", "taxable amount", "assessable value"),
    "rate": ("rate", "gst rate", "tax rate", "rate (%)"),
    "igst": ("integrated tax", "integrated tax amount", "igst amount"),
    "cgst": ("central tax", "central tax amount", "cgst amount"),
    "sgst": ("state tax", "state/ut tax", "state tax amount", "sgst/utgst", "sgst amount"),
}


class UploadError(ValueError):
    """What is wrong with the file, in words the CA can act on."""


def _mm_yyyy(period: str) -> str:
    return f"{period[:2]}-{period[2:]}"


def read_gstr2b(raw: bytes, gstin: str, period: str, later_ok: bool = False) -> dict:
    """The GSTR-2B download for this GSTIN and period (MMYYYY), checked record by record. With `later_ok`, a later
    month's GSTR-2B is accepted too (it shows bills the suppliers reported late)."""
    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise UploadError("This isn't a JSON file. On the GST portal, download GSTR-2B as JSON and upload that.") from None
    d = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(d, dict) or "docdata" not in d or "gstin" not in d or "rtnprd" not in d:
        raise UploadError("This JSON isn't a GSTR-2B download. On the GST portal, open GSTR-2B and download the JSON.")
    if d["gstin"] != gstin:
        raise UploadError(f"This GSTR-2B is for GSTIN {d['gstin']}, not this client's {gstin}.")
    ym = lambda p: str(p)[2:] + str(p)[:2]  # noqa: E731  MMYYYY sorts as YYYYMM
    if d["rtnprd"] != period and not (later_ok and re.fullmatch(r"(0[1-9]|1[0-2])\d{4}", str(d["rtnprd"]))
                                      and ym(d["rtnprd"]) > ym(period)):
        later = " or a later month (after uploading this one)" if not later_ok else " or a later month"
        raise UploadError(f"This GSTR-2B is for {_mm_yyyy(d['rtnprd'])}, not {_mm_yyyy(period)}{later}.")
    try:
        records = data.portal_records_from_2b(doc, amended=d["rtnprd"] != period)
    except (KeyError, TypeError, AttributeError, ValueError, InvalidOperation):  # Python's own text is no help to a CA
        raise UploadError("An invoice in this GSTR-2B is missing or has a wrong field. Download it again.") from None
    if not records:
        raise UploadError("This GSTR-2B has no invoices in it.")
    return doc


def _date(s: str) -> date:
    if re.fullmatch(r"\d{5}(\.0+)?", s) and 20000 < float(s) < 80000:  # an Excel date kept as its day number
        return date(1899, 12, 30) + timedelta(days=int(float(s)))
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"the date {s!r} is not a real date (use dd-mm-yyyy)")


def _amount(name: str, s: str) -> Decimal:
    try:
        v = Decimal((s or "0").replace(",", "").replace("₹", "").strip() or "0")
    except InvalidOperation:
        raise ValueError(f"{name.replace('_', ' ')} {s!r} is not a number") from None
    if not v.is_finite():
        raise ValueError(f"{name} must be finite")
    if v < 0:
        raise ValueError(f"{name.replace('_', ' ')} is negative")
    return v


def _one_row_per_invoice(rows: list[dict], errors: list[str]) -> list[dict]:
    """Registers often list a bill once per GST rate. Rows with the same supplier, invoice number, date and type but
    different rates are one bill: amounts added, rate left blank (the tax shows it). A row repeated at the same rate
    stays as it is: that is a bill entered twice, which the matcher reports as a duplicate. The same invoice number on
    a different date is a mistake to fix, not a second bill."""
    first: dict[tuple, dict] = {}
    out: list[dict] = []
    for r in rows:
        k = (r["supplier_gstin"].upper(), r["invoice_no"].upper(), r["doc_type"])
        b = first.get(k)
        if b is None:
            first[k] = r
            out.append(r)
        elif b["invoice_date"] != r["invoice_date"]:
            errors.append(f"Invoice {r['invoice_no']} of {r['supplier_gstin']} appears with two dates "
                          f"({b['invoice_date']} and {r['invoice_date']}).")
        elif any(b[col] != r[col] for col in data.PAYMENT_COLUMNS):
            errors.append(f"Invoice {r['invoice_no']} has inconsistent payment details across rows.")
        elif b["rate"] == r["rate"]:
            out.append(r)  # entered twice: kept, so the matcher can say so
        else:
            for c in ("taxable_value", "igst", "cgst", "sgst"):
                b[c] = str(Decimal(b[c]) + Decimal(r[c]))
            b["rate"] = ""
    return out


_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
MAX_XLSX_PART = 50_000_000  # an unpacked sheet bigger than this is refused (a zip can unpack to far more than it weighs)


def xlsx_rows(raw: bytes) -> list[list[str]]:
    """The first sheet of an Excel .xlsx file as rows of text, read with the standard library only."""
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        names = z.namelist()
        sheets = sorted(n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
        if not sheets or any(z.getinfo(n).file_size > MAX_XLSX_PART for n in names):
            raise UploadError("This Excel file has no sheet Vouchsafe can read. Save it as CSV and upload that.")
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
        sheet = "xl/worksheets/sheet1.xml" if "xl/worksheets/sheet1.xml" in sheets else sheets[0]
        rows = []
        for row in ElementTree.fromstring(z.read(sheet)).iter(f"{{{_NS['m']}}}row"):
            cells: dict[int, str] = {}
            for c in row.findall("m:c", _NS):
                letters = re.match(r"[A-Z]+", c.get("r", "A")).group()
                col = 0
                for ch in letters:
                    col = col * 26 + ord(ch) - 64
                v = c.find("m:v", _NS)
                if c.get("t") == "s" and v is not None:
                    text = shared[int(v.text)]
                elif c.get("t") == "inlineStr":
                    text = "".join(t.text or "" for t in c.iter(f"{{{_NS['m']}}}t"))
                else:
                    text = v.text if v is not None and v.text else ""
                    if re.fullmatch(r"-?\d+\.\d{5,}", text):  # Excel's float noise: 1696.4999999 -> 1696.50
                        text = str(Decimal(text).quantize(Decimal("0.01")))
                cells[col - 1] = text
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)] if cells else [])
        return rows
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError, IndexError):
        raise UploadError("This Excel file couldn't be read. Save it as CSV and upload that.") from None


def register_rows(raw: bytes) -> tuple[list[dict], list[str]]:
    """The purchase register's bills that read cleanly, and one sentence per row that did not. A file Vouchsafe
    can't read at all (not CSV or Excel, columns missing) raises UploadError."""
    if raw[:4] == b"PK\x03\x04":  # an Excel .xlsx (a zip), not a CSV
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows(xlsx_rows(raw))
        raw = buf.getvalue().encode()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise UploadError("Save the purchase register as a CSV file (UTF-8) or Excel (.xlsx) and upload that.") from None
    reader = csv.reader(io.StringIO(text))
    names = [h.strip().lower() for h in next(reader, [])]  # column names in any case, any order
    other = {a: col for col, aliases in ALIASES.items() for a in aliases}
    names = [n if n in data.BOOK_COLUMNS or n not in other or other[n] in names else other[n] for n in names]
    missing = [c for c in data.BOOK_COLUMNS if c not in names]
    if missing:
        raise UploadError(f"The purchase register is missing these columns: {', '.join(missing)}. "
                          f"The first row must name: {', '.join(data.BOOK_COLUMNS)}.")
    out, errors = [], []
    for n, cells in enumerate(reader, start=2):  # row 1 is the header
        row = dict(zip(names, cells))
        r = {c: (row.get(c) or "").strip() for c in (*data.BOOK_COLUMNS, "doc_type", "supplier_filing", *data.PAYMENT_COLUMNS)}
        if not any(r.values()):
            continue  # a blank line
        try:
            if not r["invoice_no"]:
                raise ValueError("the invoice number is empty")
            if not r["supplier_gstin"]:
                raise ValueError("the supplier GSTIN is empty")
            kind = data.DOC_TYPES.get((r["doc_type"] or "INV").lower())
            if kind is None:
                raise ValueError(f"doc type {r['doc_type']!r} is not INV, CRN or DBN")
            if r["supplier_filing"] and r["supplier_filing"].lower() not in ("monthly", "quarterly"):
                raise ValueError(f"supplier filing {r['supplier_filing']!r} is not monthly or quarterly")
            r["supplier_filing"] = r["supplier_filing"].lower()
            day = _date(r["invoice_date"])
            for key in ("accepted_on", "paid_on"):
                if r[key]:
                    r[key] = _date(r[key]).strftime("%d-%m-%Y")
            if r["agreed_days"] and not re.fullmatch(r"[0-9]{1,5}", r["agreed_days"]):
                raise ValueError("agreed_days must be a non-negative whole number")
            r["no_written_terms"] = r["no_written_terms"].lower()
            if r["no_written_terms"] not in ("", "yes", "no", "true", "false"):
                raise ValueError("no_written_terms must be yes, no or blank")
            if r["agreed_days"] and r["no_written_terms"] in ("yes", "true"):
                raise ValueError("conflicting written payment terms")
            if r["balance_due"]:
                balance = _amount("balance_due", r["balance_due"])
                if r["paid_on"] and balance:
                    raise ValueError("check the unpaid balance and full-payment date")
                r["balance_due"] = str(balance)
            amounts = {k: _amount(k, r[k]) for k in ("taxable_value", "rate", "igst", "cgst", "sgst")}
        except ValueError as e:
            errors.append(f"Row {n}: {e}.")
            continue
        out.append({**r, "doc_type": kind.value, "invoice_date": day.strftime("%d-%m-%Y"), **{k: str(v) for k, v in amounts.items()}})
    return _one_row_per_invoice(out, errors), errors


def read_purchase_register(raw: bytes) -> tuple[str, int]:
    """The purchase register CSV, checked, as the CSV `data.load_books` reads (dates dd-mm-yyyy, plain numbers).
    Returns (that CSV, number of bills). Any row with a problem refuses the whole file: nothing half-loaded."""
    out, errors = register_rows(raw)
    if errors:
        more = f" (and {len(errors) - MAX_ERRORS} more)" if len(errors) > MAX_ERRORS else ""
        raise UploadError(" ".join(errors[:MAX_ERRORS]) + more)
    if not out:
        raise UploadError("The purchase register has no bills in it.")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=(*data.BOOK_COLUMNS, "doc_type", "supplier_filing", *data.PAYMENT_COLUMNS), lineterminator="\n")
    w.writeheader()
    w.writerows(out)
    return buf.getvalue(), len(out)


def preview_register(raw: bytes) -> dict:
    """What a purchase register upload would load, before anything changes: bills accepted, rows skipped and why,
    the first problem with its fix, and the first few bills."""
    try:
        out, errors = register_rows(raw)
    except UploadError as e:
        return {"ok": False, "error": str(e), "fix": "Fix the file and choose it again. Nothing has changed."}
    error = errors[0] if errors else None if out else "The purchase register has no bills in it."
    return {"ok": error is None, "accepted": len(out), "skipped": errors[:MAX_ERRORS],
            "more": max(0, len(errors) - MAX_ERRORS), "error": error,
            "fix": "Correct these rows in your books' export and choose the file again. Nothing has changed."
            if error else None, "sample": out[:5]}


def preview_gstr2b(raw: bytes, gstin: str, period: str, later_ok: bool = False) -> dict:
    """What a GSTR-2B upload would load, before anything changes: its month, invoices, suppliers and GST."""
    try:
        doc = read_gstr2b(raw, gstin, period, later_ok)
    except UploadError as e:
        return {"ok": False, "error": str(e), "fix": "Download the right GSTR-2B and choose it again. Nothing has changed."}
    month = doc["data"]["rtnprd"]
    records = data.portal_records_from_2b(doc, amended=month != period)
    return {"ok": True, "error": None, "fix": None, "period": month, "later": month != period,
            "invoices": len(records), "suppliers": len({r.ctin for r in records}),
            "gst": str(sum((r.tax for r in records), Decimal(0)))}
