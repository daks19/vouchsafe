"""Return due dates for one client from gst.filing_calendar, as a list and as a calendar file."""

from __future__ import annotations

from datetime import date

from gstagent import gstin
from gstagent.agent.graph import RULES
from gstagent.models import DocType

FORMS = {"gstr1_or_iff": "GSTR-1 / IFF", "pmt06": "PMT-06 payment", "gstr3b": "GSTR-3B", "cmp08": "CMP-08"}


def upcoming(period: str, scheme: str, state_code: str, today: date, months: int = 4) -> list[dict]:
    """Due dates for `period` (MMYYYY) and the months after it."""
    mm, yyyy = int(period[:2]), int(period[2:])
    out = []
    for n in range(months):
        m, y = (mm - 1 + n) % 12 + 1, yyyy + (mm - 1 + n) // 12
        r = RULES.evaluate("gst.filing_calendar", date(y, m, 1), scheme=scheme, state_code=state_code,
                           period=f"{m:02d}{y}")
        for k, label in FORMS.items():
            d = r.value.get(k)
            if d and not (k == "gstr1_or_iff" and r.value.get("gstr1_optional")):
                out.append({"form": label, "period": f"{m:02d}-{y}", "due": d.isoformat(),
                            "days_left": (d - today).days, "rule": f"{r.rule_id}@{r.version}"})
    return sorted(out, key=lambda x: x["due"])


def closing(scheme: str, state_code: str, today: date, window: int = 90) -> list[dict]:
    """Returns whose three-year filing limit (gst.time_bar) falls in the next `window` days: GSTR-1 / IFF and GSTR-3B only."""
    out = []
    for back in range(30, 42):  # a due date falls in the month after its period, so these periods end 2-3.5 years back
        m, y = (today.month - 1 - back) % 12 + 1, today.year + (today.month - 1 - back) // 12
        r = RULES.evaluate("gst.filing_calendar", date(y, m, 1), scheme=scheme, state_code=state_code, period=f"{m:02d}{y}")
        for k in ("gstr1_or_iff", "gstr3b"):
            due = r.value.get(k)
            if not due or (k == "gstr1_or_iff" and r.value.get("gstr1_optional")):
                continue
            limit = RULES.evaluate("gst.time_bar", today, due_date=due, check_date=today)
            b = limit.value
            if 0 <= b["days_left"] <= window:
                out.append({"form": FORMS[k], "period": f"{m:02d}-{y}", "due": due.isoformat(),
                            "last_day": b["last_day"].isoformat(), "days_left": b["days_left"],
                            "rule": f"{limit.rule_id}@{limit.version}"})
    return sorted(out, key=lambda x: (x["last_day"], x["form"]))


def ics(rows: list[dict], name: str) -> str:
    clean = name.replace("\\", " ").replace(",", " ").replace(";", " ").replace("\n", " ")
    events = []
    for r in rows:
        day = r["due"].replace("-", "")
        form = r["form"].replace(" ", "").replace("/", "-")
        events += ["BEGIN:VEVENT", f"UID:{form}-{r['period']}@vouchsafe", f"DTSTAMP:{day}T000000Z",
                   f"DTSTART;VALUE=DATE:{day}", f"SUMMARY:{r['form']} for {r['period']} due ({clean})", "END:VEVENT"]
    return "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Vouchsafe//Deadlines//EN", *events,
                        "END:VCALENDAR", ""])


def msme(books: list, suppliers: dict[str, dict], today: date) -> dict:
    """Unpaid bills from micro and small suppliers on Udyam, with the date section 15 says to pay by (msme.payment_due)."""
    rows, excluded = [], {}
    for b in books:
        sup = suppliers.get(gstin.check(b.supplier_gstin_raw).gstin)
        if b.doc_type != DocType.INVOICE or not sup or not sup.get("udyam") or b.paid_on:
            continue
        if b.balance_due == 0:
            continue
        # Invoice-level terms override defaults. An absent agreement field is unknown.
        days = b.agreed_days
        if days is None and b.no_written_terms is not True:
            days = sup.get("agreed_days")
        try:
            r = RULES.evaluate("msme.payment_due", today, supplier_kind=sup["udyam"],
                               supplier_is_trader=sup.get("trader"), accepted_on=b.accepted_on,
                               agreed_days=days, no_written_terms=b.no_written_terms, check_date=today)
            v, reason = r.value, r.explanation
        except ValueError:
            v, reason = {}, "Check payment terms and acceptance date."
        if v.get("applies") is False:
            excluded[b.supplier_name] = reason
            continue
        by = v.get("pay_by")
        rows.append({"supplier": b.supplier_name, "invoice_no": b.invoice_no, "invoice_date": b.invoice_date.isoformat(),
                     "amount": str(b.taxable_value + b.tax), "accepted_on": b.accepted_on.isoformat() if b.accepted_on else None,
                     "balance_due": str(b.balance_due) if b.balance_due is not None else None,
                     "pay_by": by.isoformat() if by else None, "days_left": v.get("days_left"),
                     "late": v.get("late"), "reason": reason})
    return {"rows": sorted(rows, key=lambda r: r["pay_by"] or "9999-12-31"),
            "excluded": [{"supplier": k, "why": w} for k, w in excluded.items()]}
