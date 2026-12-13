"""What credit held back costs in cash, in one plain line. The figure is the GST held on open cases (credit.py)."""

from decimal import Decimal

from gstagent.rules.logic import rupees


def cash_line(held_gst: Decimal) -> str | None:
    if held_gst <= 0:
        return None
    return (f"{rupees(held_gst)} more to pay in cash this month while these bills wait, "
            "if your GST due is more than the credit you can use.")
