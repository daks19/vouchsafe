"""Read a GST notice and say what it asks: the model reads the printed fields, Python does everything else.

The reply date comes from the notice.reply_time rule card (conflicting dates need review), the heads are added up
here and compared with the printed total, and the covering reply is a fixed template: the model writes none of it.
Only the image goes to the model; the prompt carries no GSTIN, PAN or name.
"""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from gstagent import llm
from gstagent.agent.graph import RULES
from gstagent.extract import Read
from gstagent.models import TaxpayerProfile
from gstagent.rules.logic import notice_form, rupees
from gstagent.validate import MIN_CONFIDENCE

FIELDS = {
    "form": "the form name printed at the top, e.g. DRC-01C, DRC-01B, ASMT-10, REG-17, DRC-01",
    "reference_no": "the reference number (ARN or notice number) exactly as printed",
    "issued_on": "the date of the notice as YYYY-MM-DD",
    "gstin": "the taxpayer's 15-character GSTIN the notice is for",
    "period": "the tax period the notice is about, exactly as printed",
    "fy_start_year": "the year the financial year starts in, as four digits, if the notice names a financial year",
    "reply_by": "the printed reply deadline as YYYY-MM-DD. Never substitute a hearing date",
    "hearing_on": "the hearing date as YYYY-MM-DD, only when separately printed",
    "tax_igst": "IGST amount demanded or in difference, digits and a decimal point only",
    "tax_cgst": "CGST amount demanded or in difference, digits and a decimal point only",
    "tax_sgst": "SGST amount demanded or in difference, digits and a decimal point only",
    "tax_cess": "cess amount demanded or in difference, digits and a decimal point only",
    "interest": "interest amount, digits and a decimal point only; null if the notice shows none",
    "penalty": "penalty amount, digits and a decimal point only; null if the notice shows none",
    "late_fee": "late fee amount, digits and a decimal point only; null if the notice shows none",
    "total": "the total amount the notice prints, digits and a decimal point only",
    "reason": "the reason the notice gives, copied in one short line",
}
PROMPT = (
    "This is a GST notice issued to a taxpayer in India. Copy each field exactly as printed.\n"
    "If a field is missing, cut off, blurred or you are not sure, set value to null. Never guess or work out a "
    "value that is not printed.\nconfidence is how sure you are that value matches the print, from 0 to 1.\n\nFields:\n"
    + "\n".join(f"- {k}: {v}" for k, v in FIELDS.items())
)
_FIELD = {"type": "object", "properties": {"value": {"type": ["string", "null"]}, "confidence": {"type": "number"}},
          "required": ["value", "confidence"], "additionalProperties": False}
SCHEMA = {"type": "object", "properties": {k: _FIELD for k in FIELDS}, "required": list(FIELDS), "additionalProperties": False}
SAMPLES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "notices"


class NoticeRead(BaseModel):
    form: Read
    reference_no: Read
    issued_on: Read
    gstin: Read
    period: Read
    fy_start_year: Read
    reply_by: Read
    hearing_on: Read = Read(value=None, confidence=0)  # older records omit this field
    tax_igst: Read
    tax_cgst: Read
    tax_sgst: Read
    tax_cess: Read
    interest: Read
    penalty: Read
    late_fee: Read
    total: Read
    reason: Read


def call_model(image: bytes, media_type: str) -> str:
    """One vision call; returns the JSON text."""
    return llm.ask_json([
        {"type": "document" if media_type == "application/pdf" else "image",
         "source": {"type": "base64", "media_type": media_type, "data": base64.standard_b64encode(image).decode()}},
        {"type": "text", "text": PROMPT},
    ], SCHEMA)


def replay_sample(image: bytes, media_type: str) -> str:
    """Offline stand-in for the vision call: the recorded reply of a sample notice."""
    digest = hashlib.sha256(image).hexdigest()
    for png in SAMPLES.glob("*.png"):
        if hashlib.sha256(png.read_bytes()).hexdigest() == digest:
            return png.with_suffix(".reply.json").read_text()
    raise llm.NoCredentials("offline: only the sample notice can be read; start with --live")


def read_notice(image: bytes, media_type: str, call: Callable[[bytes, str], str] = call_model) -> NoticeRead:
    try:
        read = NoticeRead.model_validate(json.loads(call(image, media_type)))
    except (json.JSONDecodeError, ValueError) as e:
        raise llm.LLMError(f"model reply did not fit the notice schema: {e}") from e
    for r in read.__dict__.values():
        r.confidence = min(max(r.confidence, 0.0), 1.0)
        if r.value is not None and not r.value.strip():
            r.value = None
    return read


def _v(read: NoticeRead, k: str) -> str | None:
    r = getattr(read, k)
    return r.value.strip() if r.value is not None and r.confidence >= MIN_CONFIDENCE else None


def _date(read: NoticeRead, k: str) -> date | None:
    try:
        return date.fromisoformat(_v(read, k) or "")
    except ValueError:
        return None


def _amount(read: NoticeRead, k: str) -> Decimal | None:
    try:
        v = _v(read, k)
        return Decimal(v.replace(",", "").replace("₹", "").strip()).quantize(Decimal("0.01")) if v else None
    except InvalidOperation:
        return None


HEADS = (("tax_igst", "Tax: IGST"), ("tax_cgst", "Tax: CGST"), ("tax_sgst", "Tax: SGST"), ("tax_cess", "Tax: cess"),
         ("interest", "Interest"), ("penalty", "Penalty"), ("late_fee", "Late fee"))
REQUIRED = (("form", "form"), ("reference_no", "reference number"), ("issued_on", "date of the notice"),
            ("gstin", "GSTIN"), ("period", "tax period"), ("total", "total"))
NOT_READ = "(not read)"


def check(read: NoticeRead, profile: TaxpayerProfile, today: date) -> dict:
    heads = [{"head": label, "amount": f"{a:.2f}"} for k, label in HEADS if (a := _amount(read, k)) is not None]
    total = _amount(read, "total")
    got = sum((Decimal(h["amount"]) for h in heads), Decimal("0"))
    adds_up = None if total is None else abs(got - total) <= 1
    text = ("The printed total was not read clearly." if total is None
            else f"The heads add up to the printed total, {rupees(total)}." if adds_up
            else f"The heads add up to {rupees(got)}, but the notice prints {rupees(total)}. Check the notice before replying.")
    seen = _v(read, "gstin")
    form, issued = _v(read, "form"), _date(read, "issued_on")
    if form:
        form = notice_form(form)
    reply = None
    if form and issued and any(c.covers(issued) for c in RULES.cards["notice.reply_time"]):
        printed = _date(read, "reply_by")
        r = RULES.evaluate("notice.reply_time", issued, form=form, issued_on=issued, stated_reply_by=printed,
                           unclear_date=bool(read.reply_by.value and not printed), check_date=today)
        reply = {k: v.isoformat() if isinstance(v, date) else v for k, v in r.value.items()}
        reply.update(explanation=r.explanation, rule=f"{r.rule_id}@{r.version}")
    elif form and issued:
        reply = {"review": True, "explanation": "This notice predates the available rules. Verify manually."}
    else:
        reply = {"explanation": "The form or the date of the notice was not read clearly."}
    hearing = _date(read, "hearing_on")
    section = None
    fy = _v(read, "fy_start_year")
    if form == "DRC-01" and fy and fy.isdigit() and issued and any(
            c.covers(issued) for c in RULES.cards["demand.section"]):
        section = RULES.evaluate("demand.section", issued, fy_start_year=fy).explanation
    gather = reply.get("gather") or []
    cover = _cover(read, form, issued, heads, total, reply, gather)
    return {"form": form, "what": reply.get("what"), "reference_no": _v(read, "reference_no"),
            "issued_on": issued.isoformat() if issued else None, "hearing_on": hearing.isoformat() if hearing else None,
            "period": _v(read, "period"), "heads": heads,
            "total": f"{total:.2f}" if total is not None else None, "adds_up": adds_up, "adds_up_text": text,
            "gstin_ok": None if not seen else seen.upper().replace(" ", "") == profile.gstin, "reply": reply,
            "section": section, "gather": gather, "cover": cover, "cover_sha256": hashlib.sha256(cover.encode()).hexdigest(),
            "unclear": [name for k, name in REQUIRED if _v(read, k) is None]}


def _cover(read, form, issued, heads, total, reply, gather) -> str:
    nz = [f"{h['head']}: {rupees(Decimal(h['amount']))}" for h in heads if Decimal(h["amount"]) != 0]
    return "\n".join([
        f"Reply to {form or NOT_READ} {_v(read, 'reference_no') or NOT_READ}, dated "
        f"{issued.strftime('%d-%m-%Y') if issued else NOT_READ}, for {_v(read, 'period') or NOT_READ}.",
        f"{reply.get('what') or 'What the notice is about'}.",
        f"Amounts in the notice: {'; '.join(nz) + '. ' if nz else ''}Total: {rupees(total) if total is not None else NOT_READ}.",
        "Our reply: [the CA writes the explanation here].",
        "Documents attached:", *[f"- {g}" for g in gather],
        "Prepared by Vouchsafe for the CA to check. Nothing has been filed or paid."])
