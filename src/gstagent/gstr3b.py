"""A GSTR-3B draft for the CA: the form's numbered tables, filled only from figures Vouchsafe already has.

Table 4(A)(5) "All other ITC" is the Return pack's Ready to claim (`credit.breakdown`), split by tax head; every other
line says what data it needs instead of showing a number. Nothing is filed: the CA files on the GST portal.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

ZERO = Decimal("0")

# The form's tables (GSTR-3B as notified, Rule 61(5)), each with what Vouchsafe would need to fill it.
NEEDS_SALES = "A sales register (the shop's outward supplies). The sample data has purchases only."
OTHER_TABLES = [
    ("3.1", "Outward supplies and inward supplies liable to reverse charge", NEEDS_SALES +
     " Inward reverse-charge supplies (3.1(d)) also need the purchase register to mark them. Rent paid to an "
     "unregistered landlord: work it out under 'Rent paid to an unregistered landlord' on this page."),
    ("3.1.1", "Supplies through e-commerce operators (section 9(5))", NEEDS_SALES),
    ("3.2", "Inter-state supplies to unregistered persons, composition dealers and UIN holders", NEEDS_SALES),
    ("5", "Exempt, nil-rated and non-GST inward supplies", "The purchase register's exempt and nil-rated lines; "
     "the sample register has taxable bills only."),
    ("5.1", "Interest and late fee", "The filing date and the tax paid in cash. Deadlines → late fee works out the fee "
     "for a given number of days late."),
    ("6.1", "Payment of tax", "The output tax from 3.1, set off against 4(C); needs the sales register first."),
]


def _row(code: str, label: str, heads: dict | None, source: str, bills: list[dict] | None = None,
         note: str | None = None) -> dict:
    """`heads`: {"igst", "cgst", "sgst"} as Decimal, or None when Vouchsafe has no data for this line."""
    return {"code": code, "label": label, "source": source, "note": note,
            "igst": heads and heads["igst"], "cgst": heads and heads["cgst"], "sgst": heads and heads["sgst"],
            "cess": None, "total": heads and heads["igst"] + heads["cgst"] + heads["sgst"],
            "bills": bills}


def draft(money: dict, period: str) -> dict:
    """`money`: `credit.breakdown(...)`. Table 4 rows, the other tables with what each needs, and what is not in 4(A)."""
    ready = money["ready"]
    heads = {h: ready[h] for h in ("igst", "cgst", "sgst")}
    none = "No data in Vouchsafe"  # the page says once that the CA enters such lines on the portal
    table4 = [
        _row("4(A)(1)", "Import of goods", None, none),
        _row("4(A)(2)", "Import of services", None, none),
        _row("4(A)(3)", "Inward supplies liable to reverse charge (other than 1 and 2)", None,
             "Rent paid to an unregistered landlord: work it out below. The CA enters any other reverse-charge purchase."),
        _row("4(A)(4)", "Inward supplies from ISD", None, none),
        _row("4(A)(5)", "All other ITC", heads, "Return pack: Ready to claim (bills that match GSTR-2B, no open case)",
             ready["list"], f"{ready['bills']} bills. The CA checks before claiming."),
        _row("4(B)(1)", "ITC reversed: rules 38, 42, 43 and section 17(5)", None,
             "Not worked out by Vouchsafe: blocked credit and common-credit reversals are the CA's call. Bill checks flag a bill "
             "whose HSN or SAC code is in a section 17(5) category."),
        _row("4(B)(2)", "ITC reversed: others (e.g. rule 37A, supplier did not pay)", None,
             "Rule 37A and notices works out a reversal for one invoice; the CA enters the total here."),
        _row("4(C)", "Net ITC available (A) − (B)", heads, "4(A) before any reversal in 4(B)",
             None, "Shown before reversals: subtract 4(B) once the CA has entered it."),
        _row("4(D)(1)", "ITC reclaimed that was reversed under 4(B)(2) earlier", None, none),
        _row("4(D)(2)", "Ineligible ITC under section 16(4) and place-of-supply rules", None, none),
    ]
    held = money["held"]
    not_in = [{"line": "Held back", "bills": held["bills"], "gst": held["gst"],
               "why": "The supplier has not reported it, reported a different amount, or the registration was cancelled."},
              {"line": "On the portal, no bill", "bills": money["portal_only"]["bills"], "gst": money["portal_only"]["gst"],
               "why": "In GSTR-2B but the shop has no bill: not claimed. In IMS the CA keeps it Pending or rejects it."},
              {"line": "Claimable as filed, if your CA agrees", "bills": money["as_filed"]["bills"],
               "gst": money["as_filed"]["gst"], "why": "The lower amount the supplier filed; the CA decides to add it."}]
    from gstagent.agent.graph import RULES  # late: graph imports this module's callers
    on = date(int(period[2:]), int(period[:2]), 1)
    other = []
    for table, title, needs in OTHER_TABLES:
        if table in {"3.1", "3.2"}:
            needs += " " + RULES.evaluate("gst.gstr3b_lock", on, period=period, table=table).explanation
        other.append({"table": table, "title": title, "needs": needs})
    return {"period": period, "table4": table4, "other": other,
            "not_in_4a": [x for x in not_in if x["bills"]],
            "simulated": "A draft for the CA. Vouchsafe files nothing: the CA files GSTR-3B on the GST portal."}
