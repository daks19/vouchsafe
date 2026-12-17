"""Reviewable sales records and purchase-register projections. No filing or payment."""
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from gstagent.models import BookEntry, DocType


class Entry(BaseModel):
    party: str = Field(min_length=1, max_length=120)
    gstin: str = Field(default="", max_length=15)
    invoice_no: str = Field(min_length=1, max_length=40)
    invoice_date: date
    doc_type: DocType = DocType.INVOICE
    taxable: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    igst: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=2)
    cgst: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=2)
    sgst: Decimal = Field(default=0, ge=0, max_digits=14, decimal_places=2)
    rate: Decimal = Field(default=0, ge=0, le=100, max_digits=5, decimal_places=2)

    @field_validator("party", "invoice_no")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Must not be blank")
        return value.strip()

    @field_validator("gstin")
    @classmethod
    def clean_gstin(cls, value):
        return value.strip().upper()


class SalesChange(Entry):
    version: int | None = Field(default=None, ge=1)


class Remove(BaseModel):
    version: int = Field(ge=1)


def row(entry: Entry, **extra) -> dict:
    raw = entry.model_dump(mode="json", exclude={"version"})
    tax = entry.igst + entry.cgst + entry.sgst
    return {**raw, "tax": str(tax), "total": str(entry.taxable + tax), **extra}


def purchase(b: BookEntry, **extra) -> dict:
    return {"id": b.id, "party": b.supplier_name, "gstin": b.supplier_gstin_raw,
            "invoice_no": b.invoice_no, "invoice_date": b.invoice_date.isoformat(), "doc_type": b.doc_type.value,
            "taxable": str(abs(b.taxable_value)), "igst": str(abs(b.igst)), "cgst": str(abs(b.cgst)),
            "sgst": str(abs(b.sgst)), "rate": str(b.rate), "tax": str(abs(b.tax)),
            "total": str(abs(b.taxable_value) + abs(b.tax)), "source": b.source, **extra}



def totals(rows: list[dict]) -> dict:
    # Credit notes decrease recorded totals. These are bookkeeping figures, not tax payable or eligible ITC.
    def net(key):
        return sum((Decimal(r[key]) * (-1 if r["doc_type"] == "CRN" else 1) for r in rows), Decimal(0))
    return {"count": len(rows), **{k: str(net(k)) for k in ("taxable", "tax", "total")}}
