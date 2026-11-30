"""Load the synthetic dataset (or any data in the same shape) into case models."""

from __future__ import annotations

import csv
import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from gstagent.models import BookEntry, DocType, PortalRecord, TaxpayerProfile

DEFAULT_DIR = Path(os.environ.get("GSTAGENT_DATA", Path(__file__).resolve().parents[2] / "data" / "synthetic"))


# What the data folder is about. The sample shop's values are the defaults; a folder of real cases (see
# docs/real-cases.md) sets its own in scenario.json.
SCENARIO = {"period": "102026", "today": "2026-11-26", "receiver": "Manju (receives goods at the shop)",
            "cancelled": ["29CHCFC7955B1Z0", "2026-07-01"], "workflows": ["W1", "W2", "W3"], "real": False}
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


def load_books(directory: Path = DEFAULT_DIR) -> list[BookEntry]:
    """books.json (our shape), or books.csv: a purchase register with BOOK_COLUMNS, dates as dd-mm-yyyy."""
    if not (directory / "books.csv").exists():
        return [BookEntry.model_validate(b) for b in load_json("books.json", directory)]
    with open(directory / "books.csv", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if rows and (missing := set(BOOK_COLUMNS) - set(rows[0])):
        raise ValueError(f"books.csv is missing columns: {', '.join(sorted(missing))}")
    return [BookEntry(id=f"B{i:03d}", supplier_gstin_raw=r["supplier_gstin"].strip(), supplier_name=r["supplier_name"].strip(),
                      invoice_no=r["invoice_no"].strip(), invoice_date=_d(r["invoice_date"].strip()),
                      taxable_value=Decimal(r["taxable_value"] or "0"), rate=Decimal(r["rate"] or "0"),
                      igst=Decimal(r["igst"] or "0"), cgst=Decimal(r["cgst"] or "0"), sgst=Decimal(r["sgst"] or "0"),
                      source="tally_import") for i, r in enumerate(rows, 1)]


def portal_records_from_2b(gstr2b: dict) -> list[PortalRecord]:
    """Flatten GSP-shaped GSTR-2B JSON into PortalRecord rows."""
    out = []
    docdata = gstr2b["data"]["docdata"]
    for section, items_key, num_key, doc_type in (("b2b", "inv", "inum", DocType.INVOICE),
                                                  ("cdnr", "nt", "ntnum", DocType.CREDIT_NOTE)):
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
