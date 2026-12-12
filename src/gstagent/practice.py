"""The sample practice: its clients start mid-month. Each case is moved as far as `practice.json` says, through the
workspace's own buttons (approve the text shown, the shop's reply, a day passing, the CA's decision), so its history
is the agent's own."""

from __future__ import annotations

import argparse
import functools
import json
import threading
from collections.abc import Callable, Iterable
from pathlib import Path

from fastapi.testclient import TestClient

from gstagent.agent import demo

START = ("new", "asked", "with_ca", "resolved", "declined")
WORKFLOW = {"portal_only": "W1", "not_filed_will_file": "W2", "not_filed_silent": "W2", "amount_mismatch": "W2",
            "cancelled": "W3", "credit_note": "W4"}


def targets(spec: dict, case_ids: list[str]) -> dict[str, str]:
    """Case id -> how far it starts. A client's problems of one workflow pair up with its cases of that workflow in
    order: W2 by bill number (the generator numbers problem bills in spec order); W1 and W3 are alike within a
    workflow, so any fixed order does."""
    out = {}
    for wf in ("W1", "W2", "W3", "W4"):
        starts = [s for p, s in zip(spec["problems"], spec["start"]) if WORKFLOW[p] == wf]
        cases = sorted(c for c in case_ids if c.startswith(f"{wf}:"))
        assert len(starts) == len(cases), f"{spec['slug']}: {len(starts)} {wf} problems, {len(cases)} cases"
        out.update(zip(cases, starts))
    return out


def _step(ws: TestClient, cid: str, run: int, lang: str, decline: bool = False) -> bool:
    """Press the button the case waits for. False when it waits for nothing (it has ended)."""
    w = ws.get(f"/api/cases/{cid}").json()["waiting"]
    if not w:
        return False
    if w["type"] == "approval":
        r = ws.post(f"/api/cases/{cid}/approve", json={"approve": not decline, "sha256": w["sha256"]})
    elif w["type"] == "reply":
        r = ws.post(f"/api/cases/{cid}/reply", json={"run": run, "text": demo.REPLIES[lang]})
    elif w["type"] == "event":
        r = ws.post(f"/api/cases/{cid}/day", json={"run": run})
    else:
        choice = next(c for c in demo.DEMO_CHOICE if c in w["options"])
        r = ws.post(f"/api/cases/{cid}/decide", json={"choice": choice, "sha256": w["sha256"],
                                                       "reason": demo.DEMO_REASON if choice == "closed" else demo.DEMO_WHY})
    r.raise_for_status()
    return True


def start_up(ws: TestClient, spec: dict, lang: str) -> None:
    """Move each of a client's cases to where `spec["start"]` puts it."""
    cases = ws.get("/api/cases").json()
    plan, run = targets(spec, [c["case_id"] for c in cases["cases"]]), cases["run"]
    for cid, start in plan.items():
        if start == "asked":
            _step(ws, cid, run, lang)
        elif start == "declined":
            _step(ws, cid, run, lang, decline=True)
        elif start in ("with_ca", "resolved"):
            for _ in range(12):  # the longest path, W2, is 7 presses
                w = ws.get(f"/api/cases/{cid}").json()["waiting"]
                if (start == "with_ca" and w and w["type"] == "ca_decision") or not _step(ws, cid, run, lang):
                    break


OPEN_FIRST = ("new", "asked", "with_ca")  # a case still in play, best first
PATHS = (None, "arrived", "still coming")  # the shop's answer to W1: the scripted "never ordered", or these


def walk(translate: Callable[[str, str], str], sample_langs: Iterable[str]) -> None:
    """Every message the practice can send: each client's every case driven to its end, once per answer the shop
    can give. The sample shop is walked in each of `sample_langs` (the demo's --lang picks one)."""
    from gstagent import data
    from gstagent.dashboard import make_app
    from gstagent.mock_gstn.app import make_portal

    root = data.DEFAULT_DIR
    for spec in json.loads((root / "practice.json").read_text()):
        shop = data.SAMPLE if "folder" in spec else data.Shop(root / "clients" / spec["slug"])
        for lang in sample_langs if "folder" in spec else [shop.profile.preferred_language]:
            for answer in PATHS:
                ws = TestClient(make_app(lang=lang, shop=shop, portal_app=make_portal(shop), translate=translate))
                cases = ws.get("/api/cases").json()
                for c in cases["cases"]:
                    for _ in range(12):
                        w = ws.get(f"/api/cases/{c['case_id']}").json()["waiting"]
                        if w and w["type"] == "reply" and answer:
                            ws.post(f"/api/cases/{c['case_id']}/reply", json={"run": cases["run"], "text": answer})
                        elif not _step(ws, c["case_id"], cases["run"], lang):
                            break


_building = threading.Lock()


def samples() -> list[dict]:
    """The landing's questions, built once. A visitor who comes during the start-up build waits for it rather than
    building a second copy beside it (on a small host that made the first visit after a deploy fail)."""
    with _building:
        return _samples()


@functools.cache
def _samples() -> list[dict]:
    """For the landing page's phone: in each language, a question a client served in it asks its shop (a different
    client per language; English from a client no other tab shows), on a case the visitor's copy still has open, so
    following it leaves something to do. A language whose clients have no W1 case is left out. Recorded translations
    only, so it works offline."""
    from gstagent import data
    from gstagent.dashboard import make_app
    from gstagent.language import LANGUAGES
    from gstagent.mock_gstn.app import make_portal

    specs = [s for s in json.loads((data.DEFAULT_DIR / "practice.json").read_text()) if "folder" not in s]
    used: set[str] = set()

    def first_question(lang: str, candidates: list[dict]) -> dict | None:
        best = None  # (how far the visitor's copy has moved the case, client, case id, its workspace)
        for spec in candidates:
            shop = data.Shop(data.DEFAULT_DIR / "clients" / spec["slug"])
            ws = TestClient(make_app(lang=lang, shop=shop, portal_app=make_portal(shop)))
            ids = [c["case_id"] for c in ws.get("/api/cases").json()["cases"]]
            for cid, start in targets(spec, ids).items():
                rank = OPEN_FIRST.index(start) if start in OPEN_FIRST else len(OPEN_FIRST)
                if cid.startswith("W1") and (best is None or rank < best[0]):
                    best = (rank, spec, cid, ws)
        if not best:
            return None
        _, spec, cid, ws = best
        used.add(spec["slug"])
        case = ws.get(f"/api/cases/{cid}").json()
        f = case["facts"]
        return {"lang": lang, "client": spec["trade_name"], "case_id": cid, **card(ws, cid),
                "reply": demo.REPLIES[lang],
                "replies": {"arrived": demo.ARRIVED[lang], "still_coming": demo.STILL_COMING[lang],
                            "never_ordered": demo.REPLIES[lang]}, **{k: f[k] for k in ("supplier", "invoice_no", "invoice_date", "value", "tax")}}

    found = {lang: first_question(lang, [s for s in specs if s["language"] == lang]) for lang in LANGUAGES if lang != "en-IN"}
    found["en-IN"] = first_question("en-IN", [s for s in specs if s["slug"] not in used])
    out = [found[lang] for lang in LANGUAGES if found.get(lang)]
    return out


def bills() -> list[dict]:
    """The landing's other two bills, built once (see samples)."""
    with _building:
        return _bills()


@functools.cache
def _bills() -> list[dict]:
    """Beside the shop's question (samples): a bill GSTR-2B does not show as billed, so the supplier is asked (W2), and
    a supplier whose registration was cancelled, so the CA decides on the evidence (W3). Each from its own client, on
    a case the visitor's copy still has open, best first."""
    from gstagent import data
    from gstagent.dashboard import make_app
    from gstagent.mock_gstn.app import make_portal

    found = []  # (rank, kind, client slug, case id, spec, workspace)
    for spec in json.loads((data.DEFAULT_DIR / "practice.json").read_text()):
        if "folder" in spec:
            continue
        shop = data.Shop(data.DEFAULT_DIR / "clients" / spec["slug"])
        ws = TestClient(make_app(lang="en-IN", shop=shop, portal_app=make_portal(shop)))
        ids = [c["case_id"] for c in ws.get("/api/cases").json()["cases"]]
        found += [(OPEN_FIRST.index(start), cid[:2], spec["slug"], cid, spec, ws)
                  for cid, start in targets(spec, ids).items() if cid[:2] in ("W2", "W3") and start in OPEN_FIRST]
    found.sort(key=lambda x: x[:4])
    w2 = next(x for x in found if x[1] == "W2")
    w3 = next(x for x in found if x[1] == "W3" and x[2] != w2[2])  # another client
    out = []
    for _, kind, _, cid, spec, ws in (w2, w3):
        f = ws.get(f"/api/cases/{cid}").json()["facts"]
        out.append({"kind": kind, "client": spec["trade_name"], "case_id": cid, "supplier": f["supplier"], **card(ws, cid),
                    **({"invoice_no": f["invoice_no"], "invoice_date": f["invoice_date"], "amount": f["at_risk"],
                        "taxable": f["taxable"], "problem": f["problem"]}
                       if kind == "W2" else {"effective_from": f["effective_from"], "amount": f["exposed_tax"]})})
    return out


def card(ws: TestClient, cid: str) -> dict:
    """What the landing's steps show of one case, all from the app itself: the draft awaiting approval and the hash a
    person approves, the real number guard on a changed amount, the rule cards with a citation each, the dates, and
    (for a cancelled registration) the bills it covers."""
    case = ws.get(f"/api/cases/{cid}").json()
    w = case["waiting"]
    return {"to": w["to"], "text": w["text"], "text_en": w.get("text_en"), "lang": w["lang"], "sha256": w["sha256"],
            "guard": ws.get(f"/api/cases/{cid}/guard-test").json(),
            "rules": [{"id": r["id"], "title": r["title"], "citation": r["citations"][0]} for r in case["rules"]],
            "deadlines": case["deadlines"], "bills": [x["invoice_no"] for x in case["snapshots"]],
            "evidence": case["evidence"], "later": later(ws, cid, w["lang"])}


def later(ws: TestClient, cid: str, lang: str) -> dict:
    """The landing's steps 6 to 9 for one case: the client's GSTR-3B pack as it stands, then the case driven to its end
    in this throwaway copy (the shop's scripted answer, the CA's demo choice), keeping what the CA was offered."""
    g = ws.get("/api/gstr3b").json()
    ready = next(r for r in g["table4"] if r["code"] == "4(A)(5)")
    out = {"gstr3b": {"ready": ready["total"], "bills": len(ready["bills"] or []), "not_in_4a": g["not_in_4a"]},
           "decision": None}
    run = ws.get("/api/cases").json()["run"]
    for _ in range(12):  # the longest path, W2, is 7 presses
        w = ws.get(f"/api/cases/{cid}").json()["waiting"]
        if w and w["type"] == "ca_decision":
            out["decision"] = {"text": w["text"], "options": w["options"], "missing": w["missing"]}
        if not _step(ws, cid, run, lang):
            break
    v = ws.get(f"/api/cases/{cid}").json()
    return {**out, "outcome": v["outcome"],
            "timeline": [{"kind": e["kind"], "summary": e["summary"]} for e in v["timeline"] if e["kind"] != "event.received"]}


READ_FIELDS = (("supplier_name", "Supplier"), ("supplier_gstin", "Supplier GSTIN"), ("invoice_no", "Invoice number"),
               ("invoice_date_printed", "Date"), ("taxable_value", "Taxable value"), ("cgst", "CGST"), ("sgst", "SGST"),
               ("igst", "IGST"), ("total", "Total"))


@functools.cache
def bill_read() -> dict:
    """The landing's example of a bill photo read: the AI's recorded reply for a sample bill, field by field."""
    from gstagent.dashboard import SAMPLE_BILLS

    reply = json.loads((SAMPLE_BILLS / "nandi_missing_in_2b.reply.json").read_text())
    return {"fields": [{"label": label, "value": reply[k]["value"]} for k, label in READ_FIELDS if reply.get(k)]}


def record() -> None:
    """Translate, live, every practice text that has no recording, and keep each that passes the number guard.
    Fictional data only, so any AI tier may see it; figures and IDs never reach the AI (language.translate)."""
    from gstagent import guard, language, llm
    from gstagent.agent import demo
    from gstagent.language import LANGUAGES

    llm.load_dotenv()
    misses: dict[tuple[str, str], None] = {}

    def note(text: str, lang: str) -> str:
        if found := demo.RECORDED.get(text, {}).get(lang):
            return found
        misses[(text, lang)] = None
        raise llm.LLMError("not recorded yet")

    walk(note, [code for code in LANGUAGES if code != "en-IN"])
    path = Path(demo.__file__).with_name("demo_translations.json")
    book = json.loads(path.read_text(encoding="utf-8"))
    failed = []
    for text, lang in misses:
        try:
            out = language.translate(text, lang)
        except llm.LLMError as e:
            failed.append((lang, text, str(e)))
            continue
        if not guard.check(out, [text]).ok:
            failed.append((lang, text, "the number guard refused it"))
            continue
        book.setdefault(text, {})[lang] = out
        path.write_text(json.dumps(book, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")  # kept as it goes
    print(f"{len(misses) - len(failed)} recorded, {len(failed)} not:")
    for lang, text, why in failed:
        print(f"  {lang}: {why}: {text[:90]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="The sample practice")
    ap.add_argument("--record", action="store_true", help="record, live, every practice text not yet translated")
    if ap.parse_args().record:
        record()
