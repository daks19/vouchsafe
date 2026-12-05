"""Bill-reading accuracy on 40 fictional bill photos whose right answers are known.

    uv run python -m gstagent.accuracy                 # live: reads each photo once, saves the reply, scores
    uv run python -m gstagent.accuracy --offline       # rescore the saved replies, no LLM calls

Photos, replies and report.md go to data/accuracy/. A saved reply is reused, so a run cut short by the free-tier
limit picks up where it stopped. Every field is scored against the printed value. A null is "unclear" (honest),
not wrong. The number that matters most: wrong reads the validators did NOT stop ("slipped through").

These are synthetic photos. The spec also asks for 20-40 consented real bills; this is not that figure.
"""

from __future__ import annotations

import argparse
import io
import json
import random
import re
import time
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from gstagent import data, extract, gstin, llm
from gstagent.extract import BillRead
from gstagent.rules import RuleBook
from gstagent.synth.bill_images import reply, render
from gstagent.synth.generate import SUPPLIERS
from gstagent.validate import MONEY, _money, image_hash, validate

OUT = Path(__file__).resolve().parents[2] / "data" / "accuracy"
STATES = {"29": "Karnataka (29)", "33": "Tamil Nadu (33)", "27": "Maharashtra (27)", "32": "Kerala (32)"}
ITEMS = [("Door hinges, steel 4 in", "8302"), ("Wood screws, box of 100", "7318"), ("Corrugated boxes, 5-ply", "4819"),
         ("BOPP tape, 2 in", "3919"), ("HDPE bags, 50 kg", "3923"), ("Paddy seed, 25 kg", "1006"),
         ("Turmeric, whole", "0910"), ("MS angle 40x40", "7216"), ("Urea, 45 kg bag", "3102"),
         ("PVC wire 1.5 sq mm", "8544"), ("Monoblock pump 1 HP", "8413"), ("Coir rope, 10 m", "5607"),
         ("Jaggery blocks, 10 kg", "1701"), ("LED bulb 9 W", "8539")]
FIELDS = [k for k in extract.FIELDS if k not in ("rates", "other_charges")]  # helpers for the checks, not scored


def _gstin(rng: random.Random, state: str, holder: str, name: str) -> str:
    first = f"{state}{''.join(rng.choice('ABCDEFGHJKLMNPRSTUVWXYZ') for _ in range(3))}{holder}{name[0]}" \
            f"{rng.randint(1000, 9999)}{rng.choice('ABCDEFGHJKLMNPRSTUVWXYZ')}1Z"
    return first + gstin.checksum_char(first)


def bills(n: int = 40, seed: int = 40) -> list[dict]:
    """n fictional bills, a mix of easy and hard: day <= 12 (day/month swappable), dim light, tilt, blur."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        name, state, holder, rate = SUPPLIERS[i % len(SUPPLIERS)]
        day = rng.randint(1, 12) if i % 2 else rng.randint(13, 31)
        no = rng.choice([f"{''.join(w[0] for w in name.split())}/{rng.randint(100, 9999)}",
                         f"INV-{rng.randint(1, 999):04d}", f"{rng.randint(1000, 99999)}",
                         f"{name.split()[0][:3].upper()}/26-27/{rng.randint(1, 500):03d}"])
        out.append(dict(
            name=f"acc_{i + 1:02d}", supplier=name, addr=f"{rng.randint(1, 99)}, Main Road",
            gstin=_gstin(rng, state, holder, name), state=STATES[state], inv=no,
            date=(date(2026, 10, 1) + timedelta(days=day - 1)).isoformat(), rate=rate,
            split="intra" if state == "29" else "inter",
            items=[(*rng.choice(ITEMS), rng.randint(1, 400), f"{rng.randint(5, 4000)}.{rng.choice(['00', '50', '25'])}")
                   for _ in range(rng.randint(1, 4))],
            date_sep=rng.choice("-/."), tilt=rng.choice([1, 1, 2]), blur=rng.choice([0.7, 0.7, 1.2, 1.6]),
            dark=rng.choice([0, 0, 40, 70])))
    return out


def truth(b: dict) -> dict:
    t = {k: v["value"] for k, v in reply(b).items()}
    t["invoice_date_printed"] = b.get("date_sep", "-").join(reversed(b["date"].split("-")))
    return t


def same(field: str, got: str, want: str) -> bool:
    if field in MONEY:
        return _money(got) == _money(want)
    if field == "hsn":
        return set(re.findall(r"\d+", got)) == set(re.findall(r"\d+", want))
    if field == "supplier_name":
        return " ".join(got.split()).casefold() == " ".join(want.split()).casefold()
    return got.replace(" ", "") == want.replace(" ", "")


def score(b: dict, read: BillRead, image: bytes, profile, rules) -> dict:
    """Per field: ok / unclear (null) / wrong. Then: did the validators stop the bill?"""
    want = truth(b)
    fields = {}
    for k in FIELDS:
        r = getattr(read, k)
        fields[k] = "unclear" if r is None or r.value is None else "ok" if same(k, r.value, want[k]) else "wrong"
    checked = validate(read, image_hash(image), b["name"], profile, rules)
    stopped = checked.bill is None or bool(checked.resnap)
    wrong = [k for k, v in fields.items() if v == "wrong"]
    outcome = ("correct" if not wrong and not stopped else "false alarm" if not wrong
               else "caught" if stopped else "slipped through")
    return {"bill": b["name"], "fields": fields, "wrong": wrong, "outcome": outcome,
            "checks": [t.detail["check"] for t in checked.resnap],
            "hard": {k: b[k] for k in ("date_sep", "tilt", "blur", "dark")}}


def report(results: list[dict], models: Counter) -> str:
    n = len(results)
    cells = Counter(v for r in results for v in r["fields"].values())
    per_field = {k: sum(r["fields"][k] == "ok" for r in results) for k in FIELDS}
    outcomes = Counter(r["outcome"] for r in results)
    dates = [r for r in results if "invoice_date" in r["wrong"]]
    pct = lambda x, d: f"{x}/{d} ({100 * x / d:.0f}%)" if d else "0"  # noqa: E731
    lines = [
        "# Bill-reading accuracy (synthetic photos)", "",
        f"{n} fictional bill photos, {len(FIELDS)} fields each. Models that answered: "
        + ", ".join(f"{m} ×{c}" for m, c in models.most_common()) + ".", "",
        f"- **Fields read right:** {pct(cells['ok'], n * len(FIELDS))}; left blank as unclear: {cells['unclear']}; "
        f"read wrong: {cells['wrong']}.",
        f"- **Bills with every field right:** {pct(sum(not r['wrong'] and 'unclear' not in r['fields'].values() for r in results), n)}.",
        f"- **Wrong reads the validators stopped:** {outcomes['caught']}; **slipped through:** {outcomes['slipped through']}"
        f"; correct bills stopped anyway (false alarm): {outcomes['false alarm']}.",
        f"- **Wrong invoice dates:** {len(dates)}, of which slipped past the date check: "
        f"{sum(r['outcome'] == 'slipped through' for r in dates)}.", "",
        "| Field | Right |", "|---|---|", *[f"| {k} | {pct(v, n)} |" for k, v in per_field.items()], "",
        "| Bill | Outcome | Wrong fields | Checks that fired | Photo |", "|---|---|---|---|---|",
        *[f"| {r['bill']} | {r['outcome']} | {', '.join(r['wrong']) or '-'} | {', '.join(r['checks']) or '-'} | "
          f"sep {r['hard']['date_sep']} tilt×{r['hard']['tilt']} blur {r['hard']['blur']} dark {r['hard']['dark']} |"
          for r in results],
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--offline", action="store_true", help="score saved replies only")
    ap.add_argument("--pause", type=float, default=6.0, help="seconds between live calls (free-tier limit)")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    profile, rules = data.load_profile(), RuleBook.load()
    results, models = [], Counter()
    for b in bills():
        buf = io.BytesIO()
        render(b).save(buf, "PNG", optimize=True)
        image = buf.getvalue()
        (a.out / f"{b['name']}.png").write_bytes(image)
        saved = a.out / f"{b['name']}.reply.json"
        if not saved.exists():
            if a.offline:
                continue
            try:
                text = extract.call_claude(image, "image/png")
            except llm.LLMError as e:
                print(f"{b['name']}: {e}")
                continue
            saved.write_text(json.dumps({"model": llm.LAST, "reply": json.loads(text)}, indent=1))
            time.sleep(a.pause)
        rec = json.loads(saved.read_text())
        models[rec["model"]] += 1
        read = extract.read_bill(image, "image/png", call=lambda *_: json.dumps(rec["reply"]))
        r = score(b, read, image, profile, rules)
        results.append(r)
        print(f"{r['bill']}: {r['outcome']:15} {', '.join(r['wrong'])}")
    (a.out / "results.json").write_text(json.dumps(results, indent=1))
    (a.out / "report.md").write_text(report(results, models))
    print(f"\n{len(results)} bills scored -> {a.out / 'report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
