"""Synthetic data for the sample CA practice: one folder per client, each from a short spec.

Everything is fictional: names, GSTINs (checksum-valid but made up), phones (+91 90000 placeholders) and amounts.
Each problem a spec lists is seeded on purpose and recorded in expected_matches.json, so tests can check the matcher
finds it. The sample shop (Sri Lakshmi Agro Traders) keeps its own generator, generate.py.

    uv run python -m gstagent.synth.practice      # reads data/synthetic/practice.json
"""

from __future__ import annotations

import json
import random
from datetime import date
from decimal import Decimal
from pathlib import Path

from gstagent import gstin
from gstagent.language import STATE_LANGUAGE
from gstagent.synth.generate import _gstr2b_json, _j, _pan, _taxes

PERIOD = "102026"
TODAY = "2026-11-19"           # the demo date every client shares
CANCELLED_FROM = "2026-07-01"
KINDS = ("portal_only", "not_filed_will_file", "not_filed_silent", "amount_mismatch", "cancelled", "credit_note")

# state code -> fictional suppliers: (name, PAN holder letter, default rate %). October 2026 bills use 5% and 18% only:
# 12% went away with the rate reform, and the matcher flags it for review.
REGION_SUPPLIERS: dict[str, list[tuple[str, str, int]]] = {
    "33": [("Bhavani Yarn Mills", "C", 5), ("Erode Dyeing Works", "F", 18), ("Tiruppur Knit Traders", "F", 5),
           ("Salem Cotton Agency", "P", 5), ("Kongu Packing Materials", "F", 18), ("Noyyal Transport", "P", 18)],
    "29": [("Dharwad Pharma Distributors", "F", 5), ("Hubli Surgicals", "P", 18), ("Gadag Glass Bottles", "C", 18),
           ("Belgaum Medical Agencies", "F", 5), ("Unkal Cold Chain", "F", 18), ("Navanagar Printers", "P", 18)],
    "23": [("Malwa Steel Fasteners", "C", 18), ("Pithampur Pipes", "C", 18), ("Rajwada Paints", "F", 18),
           ("Dewas Tools Agency", "P", 18), ("Narmada Electric Stores", "F", 18), ("Ujjain Plywood", "P", 18)],
    "37": [("Konaseema Paddy Traders", "F", 5), ("Godavari Gunny Bags", "P", 5), ("Kakinada Rice Bran Oil", "C", 5),
           ("Eluru Machinery Spares", "F", 18), ("Tanuku Transport", "P", 18), ("Amalapuram Husk Suppliers", "P", 5)],
    "27": [("Ichalkaranji Castings", "C", 18), ("Panchganga Bearings", "F", 18), ("Sangli Rubber Works", "F", 18),
           ("Karvir Lubricants", "P", 18), ("Satara Auto Electricals", "F", 18), ("Ratnagiri Ice Factory", "P", 5),
           ("Dapoli Nets and Ropes", "F", 5), ("Chiplun Diesel Agency", "P", 18)],
    "24": [("Vatva Corrugators", "C", 18), ("Naroda Paper Mills", "C", 18), ("Sanand Adhesives", "F", 18),
           ("Kalol Printing Inks", "F", 18), ("Mehsana Poly Films", "P", 18), ("Sabar Freight Carriers", "P", 18)],
    "32": [("Idukki Cardamom Growers", "F", 5), ("Wayanad Pepper Society", "F", 5), ("Aluva Drying Works", "P", 18),
           ("Ernakulam Jute Sacks", "P", 5), ("Mattancherry Brokers", "F", 18), ("Kochi Port Movers", "C", 18)],
    "19": [("Howrah Copper Wires", "C", 18), ("Liluah Switchgear", "F", 18), ("Bally Cable Agency", "P", 18),
           ("Shibpur Electric Fittings", "F", 18), ("Ganga Lamp Works", "P", 18), ("Salkia Transport", "P", 18)],
    "21": [("Mahanadi Seeds", "F", 5), ("Kalahandi Fertiliser Depot", "P", 5), ("Jajpur Agro Chemicals", "C", 18),
           ("Balasore Sprayers", "F", 18), ("Puri Gunny Traders", "P", 5), ("Choudwar Transport", "P", 18)],
    "03": [("Doraha Gear Works", "C", 18), ("Khanna Forgings", "F", 18), ("Jalandhar Hydraulics", "F", 18),
           ("Moga Filters", "P", 18), ("Phagwara Bearings", "P", 18), ("Sutlej Freight", "F", 18)],
    "36": [("Laad Bazaar Glass Works", "P", 18), ("Golconda Lac Suppliers", "F", 5), ("Secunderabad Beads", "F", 18),
           ("Begum Bazaar Packers", "P", 18), ("Hussain Sagar Couriers", "C", 18), ("Old City Polish Works", "P", 18)],
    "09": [("Kashi Paper House", "F", 18), ("Sarnath Ink Agency", "P", 18), ("Mirzapur Board Mills", "C", 18),
           ("Chandauli Pen Makers", "F", 18), ("Lanka Office Supplies", "P", 18), ("Ghazipur Transport", "P", 18)],
    "07": [("Wazirpur Steel Rolling", "C", 18), ("Mundka Pipes", "F", 18), ("Narela Wire Products", "F", 18),
           ("Okhla Scrap Traders", "P", 18), ("Bawana Angles", "P", 18), ("Lohe Wali Gali Carriers", "F", 18)],
}
# A cancelled registration is cancelled for every buyer: these suppliers are only ever a client's cancelled one, so no
# other client buys from them as a healthy supplier.
CANCELLED_SUPPLIERS: dict[str, tuple[str, str, int]] = {
    "07": ("Jhilmil Iron Merchants", "F", 18), "23": ("Sanwer Bolt Traders", "P", 18),
    "19": ("Belur Fuse Agency", "F", 18), "33": ("Perundurai Cone Winders", "F", 5),
    "29": ("Saundatti Vial Suppliers", "P", 18), "37": ("Draksharamam Sacks", "P", 5),
    "27": ("Hatkanangle Spring Works", "F", 18), "24": ("Dholka Strapping Rolls", "P", 18),
    "32": ("Perumbavoor Sorting Shed", "F", 18), "21": ("Athagarh Pesticides", "P", 18),
    "03": ("Samrala Clutch Plates", "F", 18), "36": ("Charkaman Foil Traders", "P", 18),
    "09": ("Ramnagar Binding Works", "F", 18),
}
_ALL = [n for pool in REGION_SUPPLIERS.values() for n, _, _ in pool] + [n for n, _, _ in CANCELLED_SUPPLIERS.values()]


def _supplier(name: str, state: str, holder: str, rate: int) -> dict:
    """The same supplier has the same GSTIN and phone in every client's books."""
    pan = _pan(random.Random(name), holder, name)
    return {"gstin": gstin.build(state, pan), "name": name, "state_code": state, "default_rate": rate,
            "phone": f"+91 90000 2{_ALL.index(name):04d}", "language": STATE_LANGUAGE.get(state, "en-IN"),
            "filing": "monthly"}


def generate_client(spec: dict) -> dict[str, object]:
    """File name -> content for one client: the files a data.Shop reads, plus expected_matches.json."""
    rng = random.Random(spec["seed"])
    state = spec["state_code"]
    profile = {
        "gstin": gstin.build(state, _pan(rng, "P", spec["legal_name"])),
        "legal_name": spec["legal_name"], "trade_name": spec["trade_name"], "state_code": state,
        "city": spec["city"], "scheme": spec["scheme"], "holder_type": "individual",
        "prior_year_turnover": rng.choice(["4500000", "8000000", "12000000", "30000000"]),
        "income_kind": "business", "preferred_language": spec["language"],
        "accountant_name": "Demo CA practice", "phone": f"+91 90000 1{spec['seed'] - 100:02d}00",
    }
    local = [_supplier(n, state, h, r) for n, h, r in REGION_SUPPLIERS[state]]
    others = [(s, p) for s, pool in REGION_SUPPLIERS.items() if s != state for p in pool]
    interstate = [_supplier(n, s, h, r) for s, (n, h, r) in rng.sample(others, 2)]
    suppliers = local + interstate
    rng.shuffle(suppliers)

    problems = spec["problems"]
    unknown = set(problems) - set(KINDS)
    assert not unknown, f"{spec['slug']}: unknown problems {unknown}"
    # Suppliers with a story of their own get no other bills: the cancelled one, the one who files late when chased,
    # the one who stays silent. The rest carry the clean bills, the wrong amounts and the bills the shop never got.
    pool = [s for s in suppliers if s["state_code"] == state]
    own = {k: pool.pop() for k in ("not_filed_will_file", "not_filed_silent") if k in problems}
    rest = [s for s in suppliers if s not in own.values()]
    if "cancelled" in problems:
        assert state in CANCELLED_SUPPLIERS, f"{spec['slug']}: add a cancelled supplier for state {state}"
        name, holder, rate = CANCELLED_SUPPLIERS[state]
        own["cancelled"] = _supplier(name, state, holder, rate)
        suppliers.append(own["cancelled"])

    books, portal, expected, portal_only, event = [], [], {}, [], []
    seq = iter(range(1, 1000))

    def bill(sup: dict, txval: Decimal | None = None) -> dict:
        i = next(seq)
        prefix = "".join(w[0] for w in sup["name"].split()[:3]).upper()
        txval = txval or Decimal(rng.randrange(2000, 80000, 50))
        rate = Decimal(sup["default_rate"])
        return {"id": f"B{i:03d}", "supplier_gstin_raw": sup["gstin"], "supplier_name": sup["name"],
                "doc_type": "INV", "invoice_no": f"{prefix}/{rng.randint(10, 99)}{i:02d}",
                "invoice_date": date(2026, 10, rng.randint(1, 28)), "taxable_value": txval, "rate": rate,
                **_taxes(txval, rate, sup["state_code"], state), "source": "tally_import",
                "extraction_confidence": 1.0, "image_hash": None}

    def record(b: dict, sup: dict, supfildt: date | None = None, txval: Decimal | None = None) -> dict:
        txval = txval if txval is not None else b["taxable_value"]
        rec = {"ctin": sup["gstin"], "trdnm": sup["name"], "doc_type": "INV", "inum": b["invoice_no"],
               "dt": b["invoice_date"], "txval": txval, **_taxes(txval, b["rate"], sup["state_code"], state),
               "pos": state, "rev": "N", "itcavl": "Y", "rsn": "",
               "supfildt": supfildt or date(2026, 11, rng.choice([11, 12, 13])), "supprd": PERIOD}
        rec["val"] = rec["txval"] + rec["igst"] + rec["cgst"] + rec["sgst"]
        return rec

    def add(b: dict, scenario: str, status: str, tier: str | None = None) -> None:
        books.append(b)
        expected[b["id"]] = {"scenario": scenario, "status": status, "tier": tier}

    for _ in range(spec["clean"]):
        sup = rng.choice(rest)
        add(b := bill(sup), "clean", "matched", "exact")
        portal.append(record(b, sup))
    for n, kind in enumerate(problems):
        if kind == "portal_only":
            sup = rest[n % len(rest)]
            r = record(bill(sup), sup)
            portal.append(r)
            portal_only.append(f"{r['ctin']}|{r['inum']}")
        elif kind == "amount_mismatch":  # the supplier keyed a different taxable value
            sup = rest[n % len(rest)]
            add(b := bill(sup, Decimal(rng.randrange(12000, 80000, 50))), kind, "amount_mismatch")
            portal.append(record(b, sup, txval=b["taxable_value"] - rng.choice([1000, 4500, 9000])))
        elif kind == "not_filed_will_file":  # files GSTR-1A once chased
            add(b := bill(own[kind]), "supplier_not_filed_will_file", "missing_in_2b")
            event.append(record(b, own[kind], supfildt=date(2026, 11, 18)))
        elif kind == "not_filed_silent":
            add(bill(own[kind]), "supplier_not_filed_silent", "missing_in_2b")
        elif kind == "credit_note":  # a supplier's discount credit note in GSTR-2B, not in the purchase register (W4)
            sup = rest[n % len(rest)]
            b = bill(sup, Decimal(rng.randrange(1000, 6000, 50)))
            r = {**record(b, sup), "doc_type": "CRN", "inum": b["invoice_no"].replace("/", "/CN/", 1)}
            portal.append(r)
            portal_only.append(f"{r['ctin']}|{r['inum']}")
    if "cancelled" in own:  # bills from a supplier whose registration was cancelled from 1 Jul 2026
        for _ in range(2):
            add(b := bill(own["cancelled"]), "cancelled_supplier", "matched", "exact")
            portal.append(record(b, own["cancelled"]))

    will_file = own.get("not_filed_will_file")
    return {
        "profile.json": profile,
        "suppliers.json": suppliers,
        "books.json": books,
        f"gstr2b_{PERIOD}.json": _gstr2b_json(profile["gstin"], portal, PERIOD),
        "gstr1a_event.json": {"ctin": will_file and will_file["gstin"], "trdnm": will_file and will_file["name"],
                              "records": event},
        "scenario.json": {"period": PERIOD, "today": TODAY, "receiver": spec["receiver"],
                          "cancelled": [own["cancelled"]["gstin"], CANCELLED_FROM] if "cancelled" in own else None,
                          "workflows": ["W1", "W2", "W3", "W4"], "real": False},
        "expected_matches.json": {"books": expected, "portal_only": portal_only},
    }


def write_client(spec: dict, root: Path) -> Path:
    out = Path(root) / spec["slug"]
    out.mkdir(parents=True, exist_ok=True)
    for name, content in generate_client(spec).items():
        (out / name).write_text(json.dumps(content, indent=2, default=_j, ensure_ascii=False) + "\n")
    return out


def main() -> None:
    root = Path(__file__).resolve().parents[3] / "data" / "synthetic"
    for spec in json.loads((root / "practice.json").read_text()):
        if "folder" not in spec:  # the sample shop has its own files and generator
            print(write_client(spec, root / "clients"))


if __name__ == "__main__":
    main()
