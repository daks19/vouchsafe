"""Draft an e-way bill from a purchase bill: prefilled from the bill, checked with the ewb.* rule cards.

The shop is the recipient: when the supplier sent goods without an e-way bill, the recipient may generate one
(Rule 138(1)), and a held consignment needs one fast. Nothing is generated on the portal: the number is SIMULATED.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from decimal import Decimal

from gstagent.models import BookEntry, TaxpayerProfile

SIMULATED = "SIMULATED: drafted by Vouchsafe, not generated on the e-way bill portal. Upload the JSON there to generate."


def _check(check: str, label: str, r, ok: bool | None) -> dict:
    """One row like the bill checklist's: pass, fail or check (a CA confirms), with the card's own words."""
    result = "check" if ok is None else "pass" if ok else "fail"
    return {"check": check, "label": label, "result": result, "why": r.explanation, "rule": f"{r.rule_id}@{r.version}"}


def _portal_json(bill: BookEntry, profile: TaxpayerProfile, f: dict) -> str:
    """The e-way bill portal's bulk-upload JSON (one bill). Money goes out as exact decimal numbers, never floats."""
    num = lambda d: f"__D{d}__"  # noqa: E731 - placeholder so json.dumps writes the Decimal's own digits
    half = bill.rate / 2
    inter = bill.igst > 0
    doc = {
        "userGstin": profile.gstin, "supplyType": "I", "subSupplyType": 1, "docType": "INV",
        "docNo": bill.invoice_no, "docDate": bill.invoice_date.strftime("%d/%m/%Y"),
        "fromGstin": f["supplier_gstin"], "fromTrdName": bill.supplier_name, "fromPincode": int(f["from_pin"]),
        "fromStateCode": int(f["supplier_state"]), "actFromStateCode": int(f["supplier_state"]),
        "toGstin": profile.gstin, "toTrdName": profile.trade_name or profile.legal_name, "toPincode": int(f["to_pin"]),
        "toStateCode": int(profile.state_code), "actToStateCode": int(profile.state_code), "transactionType": 1,
        "totalValue": num(bill.taxable_value), "cgstValue": num(bill.cgst), "sgstValue": num(bill.sgst),
        "igstValue": num(bill.igst), "cessValue": 0, "totInvValue": num(f["value"]),
        "transMode": 1, "transDistance": int(f["distance_km"]), "vehicleNo": f["vehicle_no"], "vehicleType": "R",
        "itemList": [{"itemNo": 1, "productName": f"Goods as per invoice {bill.invoice_no}", "hsnCode": int(f["hsn"]),
                      "taxableAmount": num(bill.taxable_value), "cgstRate": num(Decimal(0) if inter else half),
                      "sgstRate": num(Decimal(0) if inter else half), "igstRate": num(bill.rate if inter else Decimal(0)),
                      "cessRate": 0}],
    }
    text = json.dumps({"version": "1.0.0621", "billLists": [doc], "_simulated": SIMULATED}, indent=2, ensure_ascii=False)
    return re.sub(r'"__D(-?[0-9.]+)__"', r"\1", text)


def draft(bill: BookEntry, profile: TaxpayerProfile, rules, *, hsn: str, vehicle_no: str, from_pin: str, to_pin: str,
          distance_km: int, generate_on: datetime) -> dict:
    on = generate_on.date()
    value = bill.taxable_value + bill.tax
    gstin = bill.supplier_gstin_raw.strip().upper()
    supplier_state = gstin[:2]
    inter = supplier_state != profile.state_code
    checks = []
    r = rules.evaluate("ewb.threshold", bill.invoice_date, value=value, inter_state=inter)
    checks.append(_check("needed", "E-way bill needed", r, {"yes": True, "check_state": None, "no": None}[r.value["needed"]]))
    r = rules.evaluate("ewb.doc_age", on, doc_date=bill.invoice_date, generate_on=on)
    checks.append(_check("doc_age", "Invoice not too old", r, r.value["allowed"]))
    r = rules.evaluate("ewb.vehicle_no", on, vehicle_no=vehicle_no)
    vehicle = r.value["vehicle_no"]
    checks.append(_check("vehicle", "Vehicle number", r, r.value["valid"]))
    for key, label, pin in (("from_pin", "PIN where the goods start", from_pin), ("to_pin", "PIN of the shop", to_pin)):
        r = rules.evaluate("ewb.pin", on, pin=pin)
        checks.append(_check(key, label, r, r.value["valid"]))
    r = rules.evaluate("ewb.distance", on, distance_km=distance_km, from_pin=from_pin, to_pin=to_pin)
    distance_ok = r.value["ok"]
    checks.append(_check("distance", "Distance", r, distance_ok))
    if hsn.strip():
        r = rules.evaluate("gst.hsn_digits", bill.invoice_date, hsn=hsn)
        checks.append(_check("hsn", "HSN code", r, r.value["ok"]))
    else:
        checks.append({"check": "hsn", "label": "HSN code", "result": "fail", "rule": "gst.hsn_digits@1",
                       "why": "The e-way bill needs the goods' HSN code: copy it from the bill."})
    validity = None
    if distance_ok:
        v = rules.evaluate("ewb.validity", on, validity_start_at=generate_on.isoformat(), distance_km=distance_km)
        validity = {**v.value, "why": v.explanation, "verify": v.verify_before_release, "rule": f"{v.rule_id}@{v.version}"}
    ready = all(c["result"] != "fail" for c in checks)
    out = {"bill_id": bill.id, "supplier": bill.supplier_name, "supplier_gstin": gstin, "invoice_no": bill.invoice_no,
           "invoice_date": bill.invoice_date, "value": value, "inter_state": inter, "checks": checks,
           "validity": validity, "ready": ready, "number": None, "json": None, "simulated": SIMULATED}
    if ready:
        digits = rules.evaluate("ewb.number_format", on, ewb_no="").value["expected_digits"]
        seed = int(hashlib.sha256(f"{bill.id}|{generate_on.isoformat()}|{vehicle}".encode()).hexdigest(), 16)
        number = str(seed % 10 ** digits).zfill(digits)
        assert rules.evaluate("ewb.number_format", on, ewb_no=number).value["valid_format"]
        out["number"] = number
        out["json"] = _portal_json(bill, profile, {"supplier_gstin": gstin, "supplier_state": supplier_state,
                                                   "from_pin": from_pin.strip(), "to_pin": to_pin.strip(), "value": value,
                                                   "distance_km": distance_km, "vehicle_no": vehicle,
                                                   "hsn": re.split(r"[,\s/]+", hsn.strip())[0]})
    return out
