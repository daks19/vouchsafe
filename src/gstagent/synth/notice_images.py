"""Render a fictional GST notice and the reply the reader should produce (test fixtures for the notice reader).

    uv run python -m gstagent.synth.notice_images      # needs the dev group (Pillow)

Writes tests/fixtures/notices/drc01c_sample.png and .reply.json. The page says in red that it is a sample, issued by no
tax office. All names, numbers and amounts are fictional.
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "notices"
NAME = "drc01c_sample"
W, H = 1240, 1754

LINES_TOP = ["FORM GST DRC-01C", "[See rule 88D]",
             "Intimation of difference in input tax credit available in GSTR-2B and availed in GSTR-3B",
             "Reference No: ZD2911260012345", "Date: 12-11-2026", "GSTIN: 29KEMPR1791C1ZW",
             "Legal name: Ramesh K (proprietor)", "Trade name: Sri Lakshmi Agro Traders", "Tax period: July-September 2026"]
TABLE = [("Input tax credit", "IGST", "CGST", "SGST", "Cess"),
         ("As per GSTR-2B", "0.00", "41,250.00", "41,250.00", "0.00"),
         ("Availed in GSTR-3B", "0.00", "46,668.25", "46,668.25", "0.00"),
         ("Difference", "0.00", "5,418.25", "5,418.25", "0.00")]
LINES_END = ["Total difference: Rs 10,836.50",
             "Pay the difference through DRC-03, or explain the reasons in Part B of this form, or both, within seven days.",
             "Reply by: 19-11-2026"]


def render() -> Image.Image:
    page = Image.new("RGB", (W, H), (252, 251, 247))
    d = ImageDraw.Draw(page)
    f = lambda n: ImageFont.load_default(size=n)  # noqa: E731
    ink = (25, 25, 40)
    d.text((W // 2, 70), "SAMPLE NOTICE - SIMULATED. NOT ISSUED BY ANY TAX OFFICE.", font=f(34), fill=(170, 30, 30), anchor="mm")
    y = 160
    for n, line in enumerate(LINES_TOP):
        d.text((90, y), line, font=f(34 if n == 0 else 26), fill=ink)
        y += 60 if n < 3 else 48
    y += 40
    xs = [90, 450, 650, 850, 1050]
    for r, row in enumerate(TABLE):
        d.rectangle((80, y - 12, W - 80, y + 40), outline=ink, width=2 if r == 0 else 1)
        for x, cell in zip(xs, row):
            d.text((x, y), cell, font=f(26), fill=ink)
        y += 52
    y += 40
    for line in LINES_END:
        for part in textwrap.wrap(line, 78):
            d.text((90, y), part, font=f(26), fill=ink)
            y += 44
        y += 12
    return page


def reply() -> dict:
    v = {"form": "DRC-01C", "reference_no": "ZD2911260012345", "issued_on": "2026-11-12", "gstin": "29KEMPR1791C1ZW",
         "period": "July-September 2026", "fy_start_year": None, "reply_by": "2026-11-19", "tax_igst": "0",
         "tax_cgst": "5418.25", "tax_sgst": "5418.25", "tax_cess": "0", "interest": None, "penalty": None, "late_fee": None,
         "total": "10836.50", "reason": "ITC availed in GSTR-3B exceeds ITC available in GSTR-2B"}
    return {k: {"value": val, "confidence": 0.98} for k, val in v.items()}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    render().save(OUT / f"{NAME}.png", optimize=True)
    (OUT / f"{NAME}.reply.json").write_text(json.dumps(reply(), indent=2) + "\n")
    print(f"wrote {NAME}.png and .reply.json")


if __name__ == "__main__":
    main()
