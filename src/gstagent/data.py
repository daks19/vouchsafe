"""Load the synthetic dataset (or any data in the same shape) into case models."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from gstagent.models import BookEntry, DocType, PortalRecord, TaxpayerProfile

DEFAULT_DIR = Path(os.environ.get("GSTAGENT_DATA", Path(__file__).resolve().parents[2] / "data" / "synthetic"))


# What the data folder is about. The sample shop's values are the defaults; a folder of real cases (see
# docs/real-cases.md) sets its own in scenario.json.
SCENARIO = {"period": "102026", "today": "2026-11-19", "receiver": "Manju (receives goods at the shop)",
            "cancelled": ["29CHCFC7955B1Z0", "2026-07-01"], "workflows": ["W1", "W2", "W3", "W4"], "real": False}
def real_workflows() -> list[str]:
    """A real client's case types. Credit notes (W4) only with W4_REAL=1, until a CA has checked its recommendations."""
    return ["W1", "W2", "W3", *(["W4"] if os.environ.get("W4_REAL") == "1" else [])]


if (DEFAULT_DIR / "scenario.json").exists():
    SCENARIO = {**SCENARIO, **json.loads((DEFAULT_DIR / "scenario.json").read_text())}


def gstr2b_name() -> str:
    return f"gstr2b_{SCENARIO['period']}.json"


def _d(s: str):
    return datetime.strptime(s, "%d-%m-%Y").date()


def load_json(name: str, directory: Path = DEFAULT_DIR):
    return json.loads((directory / name).read_text())


def load_profile(directory: Path = DEFAULT_DIR) -> TaxpayerProfile:
    return TaxpayerProfile.model_validate(load_json("profile.json", directory))


BOOK_COLUMNS = ("supplier_gstin", "supplier_name", "invoice_no", "invoice_date", "taxable_value", "rate",
                "igst", "cgst", "sgst")
PAYMENT_COLUMNS = ("accepted_on", "agreed_days", "no_written_terms", "paid_on", "balance_due")
DOC_TYPES = {"inv": DocType.INVOICE, "invoice": DocType.INVOICE, "crn": DocType.CREDIT_NOTE,
             "credit note": DocType.CREDIT_NOTE, "dbn": DocType.DEBIT_NOTE, "debit note": DocType.DEBIT_NOTE}


def bill_id(row: dict, before: list[dict]) -> str:
    """A register row's id, the same on every upload of the register: from the supplier, invoice number and type, so
    a case keeps its history when the CA uploads the register again (rows can move). A repeat gets -2, -3, ..."""
    sig = lambda r: "|".join((r["supplier_gstin"].strip().upper(), re.sub(r"[^0-9A-Z]", "", r["invoice_no"].upper()),  # noqa: E731
                             (r.get("doc_type") or "INV").strip().upper()))
    n = sum(sig(b) == sig(row) for b in before)
    return "B" + hashlib.sha1(sig(row).encode()).hexdigest()[:6].upper() + (f"-{n + 1}" if n else "")


def load_books(directory: Path = DEFAULT_DIR) -> list[BookEntry]:
    """books.json (our shape), or books.csv: a purchase register with BOOK_COLUMNS, dates as dd-mm-yyyy, and an
    optional doc_type column (INV, CRN or DBN; invoice when absent)."""
    if not (directory / "books.csv").exists():
        return [BookEntry.model_validate(b) for b in load_json("books.json", directory)]
    with open(directory / "books.csv", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if rows and (missing := set(BOOK_COLUMNS) - set(rows[0])):
        raise ValueError(f"books.csv is missing columns: {', '.join(sorted(missing))}")
    return [BookEntry(id=bill_id(r, rows[:i - 1]), supplier_gstin_raw=r["supplier_gstin"].strip(),
                      supplier_name=r["supplier_name"].strip(),
                      doc_type=DOC_TYPES[(r.get("doc_type") or "INV").strip().lower()],
                      invoice_no=r["invoice_no"].strip(), invoice_date=_d(r["invoice_date"].strip()),
                      taxable_value=Decimal(r["taxable_value"] or "0"), rate=Decimal(r["rate"] or "0"),
                      igst=Decimal(r["igst"] or "0"), cgst=Decimal(r["cgst"] or "0"), sgst=Decimal(r["sgst"] or "0"),
                      accepted_on=_d(r["accepted_on"]) if r.get("accepted_on") else None,
                      paid_on=_d(r["paid_on"]) if r.get("paid_on") else None,
                      agreed_days=int(r["agreed_days"]) if r.get("agreed_days") else None,
                      no_written_terms=r.get("no_written_terms") or None, balance_due=r.get("balance_due") or None,
                      source="tally_import") for i, r in enumerate(rows, 1)]


def portal_records_from_2b(gstr2b: dict, amended: bool = False) -> list[PortalRecord]:
    """Flatten GSP-shaped GSTR-2B JSON into PortalRecord rows. With `amended`, invoices a supplier corrected
    (the b2ba section, as the corrected invoice) count too: a later month's GSTR-2B is where a fix shows up."""
    out = []
    docdata = gstr2b["data"]["docdata"]
    sections = [("b2b", "inv", "inum", DocType.INVOICE), ("cdnr", "nt", "ntnum", DocType.CREDIT_NOTE)]
    for section, items_key, num_key, doc_type in sections + ([("b2ba", "inv", "inum", DocType.INVOICE)] if amended else []):
        for sup in docdata.get(section, []):
            for d in sup[items_key]:
                if "txval" not in d:  # the portal's own download puts the amounts in per-rate items
                    d = {**d, **{k: str(sum(Decimal(str(i.get(k, 0))) for i in d.get("items", [])))
                                 for k in ("txval", "igst", "cgst", "sgst")}}
                out.append(PortalRecord(
                    ctin=sup["ctin"], trdnm=sup["trdnm"], doc_type=doc_type, inum=d[num_key],
                    dt=_d(d["dt"]), val=Decimal(d["val"]), txval=Decimal(d["txval"]),
                    igst=Decimal(d["igst"]), cgst=Decimal(d["cgst"]), sgst=Decimal(d["sgst"]),
                    pos=d["pos"], rev=d["rev"], itcavl=d["itcavl"], rsn=d.get("rsn", ""),
                    supfildt=_d(sup["supfildt"]) if sup.get("supfildt") else None, supprd=sup.get("supprd"),
                ))
    return out


class Shop:
    """One client's folder: profile.json, scenario.json, books.json or books.csv, gstr2b_<period>.json and,
    optionally, suppliers.json. The sample shop is the data folder above; a real client's folder sets its own
    scenario (period, who receives goods) and gets none of the sample's demo events."""

    def __init__(self, directory: Path = DEFAULT_DIR):
        self.dir = Path(directory)
        own = json.loads((self.dir / "scenario.json").read_text()) if (self.dir / "scenario.json").exists() else {}
        base = SCENARIO if self.dir == DEFAULT_DIR else {"today": None, "cancelled": None,
                                                          "workflows": real_workflows(), "real": True}
        self.scenario = {**base, **own}
        self.period: str = self.scenario["period"]
        self.receiver: str = self.scenario["receiver"]
        self.cancelled = tuple(self.scenario.get("cancelled") or ())

    @property
    def cancellations(self) -> list[tuple[str, str]]:
        """Suppliers whose registration was cancelled from a past date, (GSTIN, yyyy-mm-dd): the sample's scripted
        one, and each one the CA reported from the GST portal (`cancelled_suppliers` in scenario.json)."""
        return ([self.cancelled] if self.cancelled else []) + [tuple(c) for c in self.scenario.get("cancelled_suppliers", [])]

    @property
    def today(self):
        """The sample's fixed demo date; a real client lives in the real today."""
        t = self.scenario.get("today")
        return datetime.strptime(t, "%Y-%m-%d").date() if t else datetime.now().date()

    @property
    def profile(self) -> TaxpayerProfile:
        return load_profile(self.dir)

    def gstr2b_file(self) -> Path:
        return self.dir / f"gstr2b_{self.period}.json"

    def gstr2b(self) -> dict:
        return json.loads(self.gstr2b_file().read_text())

    def later_gstr2b(self) -> list[dict]:
        """GSTR-2B downloads for months after this one: where a late supplier's bill shows up."""
        key = lambda p: p[2:] + p[:2]  # noqa: E731  MMYYYY sorts as YYYYMM
        files = [f for f in self.dir.glob("gstr2b_*.json") if key(f.stem[7:]) > key(self.period)]
        return [json.loads(f.read_text()) for f in sorted(files, key=lambda f: key(f.stem[7:]))]

    def books(self) -> list[BookEntry]:
        return load_books(self.dir)

    def suppliers(self) -> dict[str, dict]:
        """Supplier contacts by GSTIN (only W2 needs them; a client may have none on file)."""
        f = self.dir / "suppliers.json"
        out = {s["gstin"]: s for s in json.loads(f.read_text())} if f.exists() else {}
        reg = self.dir / "books.csv"
        if reg.exists():  # the register may say how often each supplier files (monthly / quarterly)
            with open(reg, newline="", encoding="utf-8-sig") as fh:
                for r in csv.DictReader(fh):
                    if (filing := (r.get("supplier_filing") or "").strip().lower()) in ("monthly", "quarterly"):
                        out.setdefault(r["supplier_gstin"].strip(), {})["filing"] = filing
        return out

    def ready(self) -> bool:
        """Both files a reconciliation needs are in."""
        return self.gstr2b_file().exists() and ((self.dir / "books.csv").exists() or (self.dir / "books.json").exists())


SAMPLE = Shop()
