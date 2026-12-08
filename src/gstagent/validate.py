"""Python checks on what Claude read from a bill. The model reads; these decide.

A failed check becomes a "resnap" Task (ask the shop for a clearer photo). Missing fields, a wrong
CGST/SGST-vs-IGST split or bad arithmetic block matching, since the numbers can't be trusted. An
unreadable GSTIN does not block: the matcher's anchored tier can still place the bill. Duplicate
photos are caught by the matcher through `image_hash`.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from gstagent import gstin
from gstagent.einvoice import EInvoice
from gstagent.extract import BillRead, Read
from gstagent.models import BookEntry, DocType, Task, TaxpayerProfile
from gstagent.rules import RuleBook
from gstagent.rules.logic import rupees

REQUIRED = ("supplier_name", "doc_type", "invoice_no", "invoice_date", "taxable_value", "rate", "igst", "cgst", "sgst")
MONEY = ("taxable_value", "rate", "igst", "cgst", "sgst", "total")
MIN_CONFIDENCE = 0.6
ARITH_TOLERANCE = Decimal("1.00")
RESNAP_ACTION = "Ask the shop for a clearer photo of the whole bill."
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"), 1)}


def printed_date(text: str) -> date | None:
    """A date as printed on an Indian bill: day first (01/10/2026 is 1 October). None if it isn't a full date."""
    t = text.strip()
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t):  # ISO, year first
        y, mo, d = m.groups()
    elif m := re.fullmatch(r"([A-Za-z]{3,9})\.? (\d{1,2}),? (\d{4})", t):  # Oct 1, 2026
        mo, d, y = m.groups()
    elif m := re.fullmatch(r"(\d{1,2})[/.\- ]+(\d{1,2}|[A-Za-z]{3,9})[/.,\- ]+(\d{4}|\d{2})", t):
        d, mo, y = m.groups()
    else:
        return None
    mo = int(mo) if mo.isdigit() else MONTHS.get(mo[:3].lower())
    try:
        return date(int(y) + (2000 if len(y) == 2 else 0), mo, int(d))
    except (TypeError, ValueError):
        return None


def image_hash(image: bytes) -> str:
    # shortcut: exact-bytes hash catches the same file sent twice, not a second photo of the same bill;
    # switch to a perceptual hash (e.g. imagehash.phash) once real photos come in.
    return hashlib.sha256(image).hexdigest()[:16]


@dataclass
class Checked:
    bill: BookEntry | None                 # None when the numbers can't be matched yet
    resnap: list[Task] = field(default_factory=list)
    einvoice: dict | None = None           # the e-invoice QR: what it confirmed, filled in or contradicted


def _money(v: str | None) -> Decimal | None:
    try:
        return Decimal(re.sub(r"[₹,\s]|Rs\.?", "", v)) if v else None
    except InvalidOperation:
        return None


QR_FIELDS = {"supplier_gstin": "supplier GSTIN", "buyer_gstin": "buyer GSTIN", "invoice_no": "invoice number",
             "invoice_date": "invoice date", "doc_type": "document type", "total": "invoice total"}


def _agrees(k: str, got: str, want: str) -> bool:
    if k == "total":
        a, b = _money(got), _money(want)
        return a is not None and b is not None and abs(a - b) <= ARITH_TOLERANCE
    return re.sub(r"\s", "", got).upper() == re.sub(r"\s", "", want).upper()


def validate(read: BillRead, img_hash: str, bill_id: str, profile: TaxpayerProfile, rules: RuleBook,
             qr: EInvoice | None = None) -> Checked:
    """The checks on what the AI read. With the bill's e-invoice QR (einvoice.read), its exact fields come first: a
    field the AI left blank or unsure is taken from the QR, and a field it read differently stops the bill."""
    if qr is None:
        return _validate(read, img_hash, bill_id, profile, rules)
    want = {"supplier_gstin": qr.seller_gstin, "buyer_gstin": qr.buyer_gstin, "invoice_no": qr.doc_no,
            "invoice_date": qr.doc_date.isoformat(), "doc_type": qr.doc_type, "total": str(qr.total)}
    fixed, info = {}, {"irn": qr.irn, "confirmed": [], "filled": [], "differs": [], "signature_checked": False}
    for k, v in want.items():
        r = getattr(read, k)
        if r.value is None or r.confidence < MIN_CONFIDENCE:
            fixed[k] = Read(value=v, confidence=1.0)
            info["filled"].append(k)
        elif _agrees(k, r.value, v):
            fixed[k] = Read(value=r.value, confidence=1.0)
            info["confirmed"].append(k)
        else:
            info["differs"].append(f"{QR_FIELDS[k]}: the QR says {v}, the photo was read as {r.value}")
    if info["differs"]:
        task = Task(id=f"{bill_id}-resnap-1", kind="resnap", detail={
            "check": "einvoice", "blocks_matching": True, "rule": "validator.einvoice", "citations": [],
            "reason": "The bill's e-invoice QR code disagrees with what was read: " + "; ".join(info["differs"]) + ".",
            "action": "Check the bill by hand: the QR code is exact, so either the photo was misread or the printed "
                      "bill doesn't match what the supplier reported."})
        return Checked(None, [task], info)
    checked = _validate(read.model_copy(update=fixed), img_hash, bill_id, profile, rules)
    checked.einvoice = info
    return checked


def _validate(read: BillRead, img_hash: str, bill_id: str, profile: TaxpayerProfile, rules: RuleBook) -> Checked:
    tasks: list[Task] = []

    def resnap(check: str, reason: str, blocks: bool, rule: str | None = None, citations: list[str] = (),
               action: str = RESNAP_ACTION) -> None:
        tasks.append(Task(id=f"{bill_id}-resnap-{len(tasks) + 1}", kind="resnap", detail={
            "check": check, "reason": reason, "blocks_matching": blocks, "rule": rule or f"validator.{check}",
            "citations": list(citations), "action": action}))

    # 1. Every field the matcher needs is present, readable and confident.
    f = {k: getattr(read, k) for k in BillRead.model_fields}
    nums = {k: _money(f[k].value) for k in MONEY}
    try:
        inv_date = date.fromisoformat(f["invoice_date"].value or "")
    except ValueError:
        inv_date = None
    doc_ok = f["doc_type"].value in {d.value for d in DocType}
    # a bill with several GST rates: the model lists them; then a single "rate" isn't needed
    rates = sorted({r for x in (f["rates"].value or "").split(",") if (r := _money(x.replace("%", ""))) is not None}) \
        if f.get("rates") and f["rates"].confidence >= MIN_CONFIDENCE else []
    if len(rates) > 1 and nums["rate"] is None:
        f["rate"] = type(f["rates"])(value=str(rates[-1]), confidence=f["rates"].confidence)
        nums["rate"] = rates[-1]
    unclear = [k for k in REQUIRED if f[k].value is None or f[k].confidence < MIN_CONFIDENCE
               or (k in nums and nums[k] is None) or (k == "invoice_date" and inv_date is None)
               or (k == "doc_type" and not doc_ok)]
    if unclear:
        resnap("fields", f"Could not read clearly: {', '.join(unclear)}.", blocks=True)
        return Checked(None, tasks)

    # 1b. The date as printed, read day first, must agree with the model's date (a model once read 01/10 as 10 Jan).
    p = f.get("invoice_date_printed")
    shown = printed_date(p.value) if p and p.value else None
    if shown and shown != inv_date:
        resnap("date", f"The bill shows the date as '{p.value}'. Read day first, as on Indian bills, that is "
                       f"{shown:%d-%m-%Y}, but it was read as {inv_date:%d-%m-%Y}.", blocks=True,
               action="Ask the shop to confirm the invoice date before anyone is asked about this bill.")
        return Checked(None, tasks)

    taxable, rate, igst, cgst, sgst, total = (nums[k] for k in MONEY)
    tax = igst + cgst + sgst

    # 1c. The bill must be made out to this shop: credit is only for a bill in the buyer's own GSTIN.
    b = f["buyer_gstin"]
    bg = gstin.check(b.value or "") if b.value and b.confidence >= MIN_CONFIDENCE else None
    if bg and bg.valid and bg.gstin != profile.gstin:
        resnap("buyer", f"The bill is made out to GSTIN {bg.gstin}, not this shop's {profile.gstin}. Credit can only "
                        "be claimed on a bill in the shop's own GSTIN.", blocks=True,
               action="Ask the supplier for a bill in the shop's GSTIN; check whether this bill belongs to the shop.")
        return Checked(None, tasks)

    # 2. GSTIN check digit, with the position-14 'Z' repair (gstin.py).
    g = gstin.check(f["supplier_gstin"].value or "")
    if not g.valid:
        resnap("gstin", f"Supplier GSTIN on the photo failed the check: {g.reason}.", blocks=False,
               action="Ask the shop for a clearer photo of the supplier GSTIN.")

    # 3. State codes decide CGST+SGST or IGST (rule card gst.tax_split).
    pos = f["place_of_supply"].value
    if not (pos and re.fullmatch(r"\d{2}", pos) and f["place_of_supply"].confidence >= MIN_CONFIDENCE):
        pos = profile.state_code  # goods delivered to the shop: place of supply is the shop's state
    if g.valid:
        r = rules.evaluate("gst.tax_split", inv_date, supplier_state=g.state_code, place_of_supply=pos,
                           igst=igst, cgst=cgst, sgst=sgst)
        if not r.value["ok"]:
            resnap("tax_split", r.explanation, blocks=True, rule=f"{r.rule_id}@{r.version}", citations=r.citations,
                   action=RESNAP_ACTION + " If the print really shows this, ask the supplier for a corrected invoice.")

    # 4. Arithmetic: tax is rate% of taxable value (between the lowest and highest rate on a multi-rate bill); total
    # is taxable value plus tax plus any freight, packing, round-off or TCS printed after the tax.
    if len(rates) > 1:
        lo, hi = taxable * rates[0] / 100, taxable * rates[-1] / 100
        if not lo - ARITH_TOLERANCE <= tax <= hi + ARITH_TOLERANCE:
            resnap("arithmetic", f"Tax on the bill is {rupees(tax)}, but at rates from {rates[0]}% to {rates[-1]}% "
                                 f"on {rupees(taxable)} it must be between {rupees(lo)} and {rupees(hi)}.", blocks=True)
    else:
        expected_tax = taxable * rate / 100
        if abs(tax - expected_tax) > ARITH_TOLERANCE:
            resnap("arithmetic", f"Tax on the bill is {rupees(tax)}, but {rate}% of {rupees(taxable)} is "
                                 f"{rupees(expected_tax)}.", blocks=True)
    o = f.get("other_charges")
    other = (_money(o.value) or Decimal("0")) if o and o.value and o.confidence >= MIN_CONFIDENCE else Decimal("0")
    if total is not None and f["total"].confidence >= MIN_CONFIDENCE             and abs(total - (taxable + tax + other)) > ARITH_TOLERANCE:
        extra = f" plus other charges {rupees(other)}" if other else ""
        resnap("arithmetic", f"Total on the bill is {rupees(total)}, but taxable value plus tax{extra} is "
                             f"{rupees(taxable + tax + other)}.", blocks=True)

    if any(t.detail["blocks_matching"] for t in tasks):
        return Checked(None, tasks)
    bill = BookEntry(
        id=bill_id, supplier_gstin_raw=f["supplier_gstin"].value or "", supplier_name=f["supplier_name"].value,
        doc_type=DocType(f["doc_type"].value), invoice_no=f["invoice_no"].value, invoice_date=inv_date,
        taxable_value=taxable, rate=rate, igst=igst, cgst=cgst, sgst=sgst, source="whatsapp_photo",
        extraction_confidence=min(f[k].confidence for k in REQUIRED), image_hash=img_hash)
    return Checked(bill, tasks)
