"""Return due dates for one client from gst.filing_calendar, as a list and as a calendar file."""

from __future__ import annotations

from datetime import date

from gstagent.agent.graph import RULES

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
