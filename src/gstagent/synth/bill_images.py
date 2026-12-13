"""Render fictional bill photos and the Claude reply each should produce (test fixtures).

    uv run python -m gstagent.synth.bill_images [name ...]   # needs the dev group (Pillow); no name: all of them

Writes tests/fixtures/bills/<name>.png and <name>.reply.json. The replies it writes are hand-made in
the reply schema (gstagent.extract.SCHEMA). The committed ones are live Gemini recordings (27 Nov): rerunning
this overwrites them, so re-record after with `python -m gstagent.ca_queue <png> --save-reply <name>.reply.json`.
All names, GSTINs and amounts are fictional.
"""

from __future__ import annotations

import json
import random
import textwrap
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "bills"
BUYER = ("Sri Lakshmi Agro Traders", "Sayyaji Rao Road, Mysuru 570001", "29KEMPR1791C1ZW")

BILLS = [
    # Not in GSTR-2B: the supplier has not reported it -> ITC at risk.
    dict(name="nandi_missing_in_2b", supplier="Nandi Hardware", addr="14, Ashoka Road, Mysuru 570001",
         gstin="29SMBPN4622B1ZW", inv="NH/2291", date="2026-10-27", rate=18, split="intra",
         items=[("Door hinges, steel 4 in", "8302", 120, "62.50"), ("Wood screws, box of 100", "7318", 40, "175.00")]),
    # The 2B record with no bill (portal_only): this photo matches it exactly -> nothing for the CA.
    dict(name="chamundi_matches_2b", supplier="Chamundi Packaging", addr="Plot 22, Hebbal Industrial Area, Mysuru",
         gstin="29CHCFC7955B1Z0", inv="CP/7781", date="2026-10-01", rate=18, split="intra",
         items=[("Paper sacks, kraft, 25 kg", "4819", 2000, "25.00"), ("BOPP tape, 2 in", "3919", 400, "30.00")]),
    # IGST charged although supplier and shop are both in Karnataka -> tax-split check fails -> re-snap.
    dict(name="kaveri_wrong_split", supplier="Kaveri Plastics", addr="5th Cross, Bannimantap, Mysuru",
         gstin="29SDHCK2013S1ZF", inv="KP/1102", date="2026-10-20", rate=18, split="inter",
         items=[("HDPE bags, 50 kg", "3923", 500, "16.00")]),
    # A caterer's staff lunch: the bill is fine, but credit on food may be blocked by section 17(5)(b)(i) -> the CA checks.
    dict(name="hebbal_staff_lunch", supplier="Hebbal Caterers", addr="12, Ring Road, Hebbal, Mysuru 570016",
         gstin="29AAJFH4821K1Z2", inv="HC/0412", date="2026-10-30", rate=5, split="intra",
         items=[("Staff lunch, plates", "996331", 18, "120.00"), ("Tea and snacks", "996331", 18, "30.00")]),
]


def totals(b: dict) -> dict:
    taxable = sum(Decimal(q) * Decimal(p) for _, _, q, p in b["items"])
    tax = taxable * b["rate"] / 100
    half = (tax / 2).quantize(Decimal("0.01"))
    igst, cgst, sgst = (tax, Decimal(0), Decimal(0)) if b["split"] == "inter" else (Decimal(0), half, half)
    return {"taxable": taxable, "igst": igst, "cgst": cgst, "sgst": sgst, "total": taxable + igst + cgst + sgst}


_ONES = ("", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen",
         "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen")
_TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")


def _words(n: int) -> str:
    for size, name in ((10000000, "Crore"), (100000, "Lakh"), (1000, "Thousand"), (100, "Hundred")):
        if n >= size:
            return f"{_words(n // size)} {name} {_words(n % size)}".strip()
    return _ONES[n] if n < 20 else f"{_TENS[n // 10]} {_ONES[n % 10]}".strip()


def in_words(x: Decimal) -> str:
    """As printed on an Indian bill: 'Rupees One Lakh Two and Fifty Paise Only'."""
    rupee, paise = divmod(int((x * 100).to_integral_value()), 100)
    return f"Rupees {_words(rupee)}{f' and {_words(paise)} Paise' if paise else ''} Only"


def _s(x: Decimal) -> str:
    return f"{x:.2f}"


def reply(b: dict) -> dict:
    t = totals(b)
    v = {"supplier_name": b["supplier"], "supplier_gstin": b["gstin"], "buyer_gstin": BUYER[2], "doc_type": "INV",
         "invoice_no": b["inv"], "invoice_date": b["date"], "place_of_supply": "29",
         "hsn": ", ".join(i[1] for i in b["items"]), "taxable_value": _s(t["taxable"]), "rate": str(b["rate"]),
         "igst": _s(t["igst"]), "cgst": _s(t["cgst"]), "sgst": _s(t["sgst"]), "total": _s(t["total"]),
         "item_lines": ";".join(f"{q}|{p}|{_s(Decimal(q) * Decimal(p))}" for _, _, q, p in b["items"]),
         "amount_in_words": in_words(t["total"])}
    rnd = random.Random(b["name"])
    return {k: {"value": val, "confidence": round(rnd.uniform(0.88, 0.99), 2)} for k, val in v.items()}


def render(b: dict) -> Image.Image:
    t = totals(b)
    W, H = 1000, 1300
    page = Image.new("RGB", (W, H), (250, 247, 238))
    d = ImageDraw.Draw(page)
    f = lambda n: ImageFont.load_default(size=n)  # noqa: E731
    ink, grey = (25, 25, 40), (90, 90, 100)
    d.text((W // 2, 50), b["supplier"].upper(), font=f(44), fill=ink, anchor="mm")
    d.text((W // 2, 100), b["addr"], font=f(22), fill=grey, anchor="mm")
    d.text((W // 2, 132), f"GSTIN: {b['gstin']}    State: {b.get('state', 'Karnataka (29)')}", font=f(22), fill=ink,
           anchor="mm")
    d.text((W // 2, 185), "TAX INVOICE", font=f(32), fill=ink, anchor="mm")
    d.line((50, 210, W - 50, 210), fill=ink, width=2)
    dd = b.get("date_sep", "-").join(reversed(b["date"].split("-")))
    d.text((60, 230), f"Invoice No: {b['inv']}", font=f(24), fill=ink)
    d.text((W - 60, 230), f"Date: {dd}", font=f(24), fill=ink, anchor="ra")
    d.text((60, 275), f"Bill to: {BUYER[0]}", font=f(22), fill=ink)
    d.text((60, 305), BUYER[1], font=f(20), fill=grey)
    d.text((60, 335), f"GSTIN: {BUYER[2]}    Place of supply: 29-Karnataka", font=f(20), fill=ink)

    cols = [60, 110, 520, 640, 740, 840]
    y = 390
    d.rectangle((50, y - 10, W - 50, y + 30), outline=ink, width=2)
    for x, h in zip(cols, ["#", "Description", "HSN", "Qty", "Rate", "Amount"]):
        d.text((x, y), h, font=f(22), fill=ink)
    for n, (desc, hsn, qty, price) in enumerate(b["items"], 1):
        y += 45
        amt = Decimal(qty) * Decimal(price)
        for x, s in zip(cols, [str(n), desc, hsn, str(qty), price, _s(amt)]):
            d.text((x, y), s, font=f(21), fill=ink)
    y += 60
    d.line((50, y, W - 50, y), fill=ink, width=1)
    lines = [("Taxable value", t["taxable"])]
    if b["split"] == "inter":
        lines.append((f"IGST @ {b['rate']}%", t["igst"]))
    else:
        lines += [(f"CGST @ {b['rate'] / 2:g}%", t["cgst"]), (f"SGST @ {b['rate'] / 2:g}%", t["sgst"])]
    lines.append(("TOTAL (Rs.)", t["total"]))
    for label, val in lines:
        y += 40
        d.text((560, y), label, font=f(24), fill=ink)
        d.text((W - 60, y), _s(val), font=f(24), fill=ink, anchor="ra")
    for line in textwrap.wrap("Amount in words: " + in_words(t["total"]), 72):
        y += 45
        d.text((60, y), line, font=f(22), fill=ink)
    if b.get("qr"):  # an e-invoice: the signed QR code the invoice portal returns, printed bottom left
        import zxingcpp
        code = zxingcpp.create_barcode(b["qr"], zxingcpp.BarcodeFormat.QRCode).to_image(scale=4)
        qr = Image.frombytes("L", (code.shape[1], code.shape[0]), bytes(memoryview(code))).convert("RGB")
        page.paste(qr, (60, H - 120 - qr.size[1]))
        d.text((60, H - 110), "e-Invoice (IRN): " + b.get("irn", "")[:24], font=f(16), fill=grey)
    d.text((W - 60, H - 120), f"For {b['supplier']}", font=f(22), fill=ink, anchor="ra")
    d.text((W - 60, H - 60), "Authorised signatory", font=f(20), fill=grey, anchor="ra")
    d.text((60, H - 60), "Goods once sold will not be taken back. E.&O.E.", font=f(18), fill=grey)

    fade = b.get("fade", 0)  # a thermal-printer bill fading with age: the ink goes grey
    if fade:
        page = page.point(lambda p: min(255, p + fade))
    # Make it look photographed: slight tilt on a table, soft focus, uneven light.
    rnd = random.Random(b["name"])
    photo = Image.new("RGB", (W + 160, H + 160), (118, 96, 72))
    tilt = rnd.uniform(-2.5, 2.5) * b.get("tilt", 1)
    photo.paste(page.rotate(tilt, expand=False, fillcolor=(118, 96, 72)), (80, 80))
    dark = b.get("dark", 0)  # 0 = room light; higher = dimmer shop
    shade = Image.linear_gradient("L").resize(photo.size).point(lambda p: 205 - dark + p // 5)
    photo = Image.composite(photo, Image.new("RGB", photo.size, (0, 0, 0)), shade)
    if b.get("noise"):  # a cheap phone camera in poor light: grain
        grain = Image.effect_noise(photo.size, b["noise"]).convert("RGB")
        photo = Image.blend(photo, grain, 0.18)
    if b.get("fold"):  # a crease across the bill: a dark band where the paper was folded
        dd2 = ImageDraw.Draw(photo)
        y = photo.size[1] * b["fold"] // 100
        dd2.rectangle((0, y - 6, photo.size[0], y + 6), fill=(70, 60, 50))
    return photo.filter(ImageFilter.GaussianBlur(b.get("blur", 0.7)))


def main(only: list[str] | None = None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for b in BILLS:
        if only and b["name"] not in only:
            continue
        render(b).save(OUT / f"{b['name']}.png", optimize=True)
        (OUT / f"{b['name']}.reply.json").write_text(json.dumps(reply(b), indent=2) + "\n")
        print(f"wrote {b['name']}.png and .reply.json")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)  # names given: render only those (the others' live recordings stay)
