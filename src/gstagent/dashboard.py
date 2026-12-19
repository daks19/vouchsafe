"""The CA workspace: one page over the live agent. The owner approves what goes out; the CA decides each hand-off.

    uv run python -m gstagent.dashboard                                   # rehearsal: offline, no keys, simulated channel
    uv run python -m gstagent.dashboard --live                            # the LLM translates and reads replies
    uv run python -m gstagent.dashboard --lang ta-IN --channel telegram   # W1 goes to the Telegram demo chat (live)

Then open http://localhost:8000 (build the page first: cd frontend && npm install && npm run build).
Portal, supplier events and data are SIMULATED. With --channel telegram, messages to the shop are real and go only
to TELEGRAM_DEMO_CHAT; messages to suppliers stay simulated (one phone on stage).
"""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from decimal import Decimal
import functools
import hashlib
import logging
import os
import secrets
import tempfile
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable
from urllib.parse import unquote

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from gstagent import ledger
from gstagent import audit_api, conversations_api, deadlines_api, reconcile_api, rules_api, suppliers_api
from gstagent import assistant, ca_queue, credit, data, extract, gstin, guard, impact, language, llm, meter, owner, portfolio, readback, tally
from gstagent import live_ai as live_ai_mod
from gstagent.cash_line import cash_line
from gstagent import today as today_page
from gstagent import evidence, ewaybill, gstr3b, notice as notice_mod, priority, stress, trace
from gstagent.agent import cases as agent_cases, demo, reply
from gstagent.rules.logic import rupees
from gstagent.agent.graph import RULES, Agent, _dd, ca_problem, stamp, filed_diffs, guard_demo
from gstagent.channels import live, telegram, voice
from gstagent.matcher import AMOUNT_TOLERANCE, key, norm_inv, reconcile
from gstagent.models import BookEntry, MatchStatus
from gstagent.mock_gstn.app import app as mock_app
from gstagent.llm import LLMError
from gstagent.validate import MIN_CONFIDENCE

log = logging.getLogger("gstagent.dashboard")
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
DEMO_PHOTOS = 20  # bill photos the demo keeps in memory; older ones keep their review but not the picture
RULE_IDS = {"W1": ["ims.treatment"], "W2": ["itc.time_limit_16_4", "itc.gstr1a_flow"], "W3": ["itc.evidence_pack"],
            "W4": ["itc.credit_note", "ims.treatment"]}
STATUS = {"approval": "waiting_approval", "reply": "waiting_reply", "event": "waiting_supplier",
          "ca_decision": "waiting_ca"}
SAMPLES = ["Kaveri Textiles (sample)", "Nandini Medicals (sample)"]  # not clickable: the demo has one client
# shortcut: offline, only the sample photos can be read (their recorded replies); live reads any photo.
SAMPLE_BILLS = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "bills"
MAX_PHOTO = 10_000_000
USER_HEADER = "x-vouchsafe-user"  # set by the sign-in layer (workspaces.py) only
ROLE_HEADER = "x-vouchsafe-role"  # ca | assistant | owner, set by the sign-in layer only (none in the demo)
CA_ONLY = "Only the CA approves what goes out. An assistant prepares the case; ask your CA to approve it."
ACCURACY = Path(__file__).resolve().parents[2] / "data" / "accuracy"
PUBLISHED = Path(__file__).resolve().parent / "published" / "accuracy"  # in the package: the public demo image has it
PUBLISHED_ACCURACY = "40 fictional printed bill photos, 594 of 600 fields read right, no silent errors (5 Dec 2026)."
# What is real and what is simulated, said plainly for anyone checking the claims.
REAL_OR_NOT = [
    ("Bill photo reading", "Real", "An AI vision model reads the photo; Python checks decide whether to trust it."),
    ("E-invoice QR on a bill", "Real", "Read without any AI and checked against what the AI read; its signature "
                                       "is not verified yet."),
    ("Rules (deadlines, IMS, tax split, s.16(4))", "Real", "Rule cards with dates, citations and worked examples."),
    ("Messages to the shop", "Real on Telegram", "Text and a voice note in the person's language; WhatsApp needs "
                                                  "Meta business verification first."),
    ("Voice", "Real", "Sarvam text-to-speech and speech-to-text, in Indian languages."),
    ("Reading the shop's reply", "Real", "The AI picks one of four answers; it never decides the outcome."),
    ("GST portal (GSTR-2B, IMS)", "Simulated", "Student teams can't get GSP access. The CA uploads GSTR-2B and "
                                               "applies IMS actions on the portal from Vouchsafe's list."),
    ("Messages to suppliers", "Simulated on stage", "In the product they go to each supplier's linked chat."),
    ("Filing and payments", "Never", "Vouchsafe prepares; a person approves and files. It never moves money."),
]


@functools.cache
def sample_buyer(photo: Path) -> str | None:
    """The buyer GSTIN on a sample bill (from its recorded reply), so each client offers only its own samples."""
    f = photo.with_suffix(".reply.json")
    return json.loads(f.read_text()).get("buyer_gstin", {}).get("value") if f.is_file() else None


def replay_sample(image: bytes, media_type: str) -> str:
    """Offline stand-in for the vision call: the recorded reply of a sample bill photo."""
    digest = hashlib.sha256(image).hexdigest()
    for png in SAMPLE_BILLS.glob("*.png"):
        if hashlib.sha256(png.read_bytes()).hexdigest() == digest:
            return png.with_suffix(".reply.json").read_text()
    raise llm.NoCredentials("offline: only the sample bills in tests/fixtures/bills can be read; start with --live")


def shop_only(send: Callable[[dict], str]) -> Callable[[dict], str]:
    """Only the shop's messages (W1, sent with a voice note) go out for real; supplier messages stay simulated."""
    return lambda item: send(item) if item.get("voice") else "simulated channel (one phone on stage)"


class RuleInputs(BaseModel):
    inputs: dict = {}
    on: date | None = None


class ImsDecision(BaseModel):
    key: str
    action: str
    reason: str = ""


class ImsUndo(BaseModel):
    key: str


class AuditCopy(BaseModel):
    events: list[dict]
    fingerprint: str


class Approval(BaseModel):
    approve: bool
    sha256: str
    by_hand: bool = False  # the person sends it themselves (WhatsApp click-to-send); Vouchsafe sends nothing


class Decision(BaseModel):
    choice: str
    note: str = ""
    reason: str = ""
    not_applicable: list[str] = []
    amounts: dict[str, str] = {}  # a credit note accepted with another reduction: the CA's amount per tax head
    sha256: str


class StressPress(BaseModel):
    fault: str


def _faulty(classify: Callable[[str, str], str], deliver: Callable[[dict], str] | None, armed: dict):
    """The demo's AI and channel, with the stress test's one-off faults (stress.run arms and disarms them)."""
    def reading(question: str, reply_text: str) -> str:
        if armed["fault"] == "ai_down":
            raise LLMError("SIMULATED: the AI service did not answer")
        return classify(question, reply_text)

    def sending(item: dict) -> str:
        if armed["fault"] == "send_fails":
            raise telegram.TelegramError("SIMULATED: the message did not go out")
        if deliver is None or armed["fault"]:  # while a button runs, nothing reaches a phone
            return "simulated channel"
        return deliver(item)
    return reading, sending


class Confirm(BaseModel):
    sha256: str  # hash of the read-back text the owner saw


class NoteSend(BaseModel):
    lang: str    # the language the note was shown in
    sha256: str  # hash of the note text the CA saw


class RcmRent(BaseModel):
    landlord: str = Field("", max_length=120)
    address: str = Field("", max_length=120)
    rent: Decimal = Field(gt=0, le=100_000_000)
    received_on: date
    paid_on: date | None = None
    invoice_issued_on: date | None = None
    supplier_state: str | None = None
    property_state: str | None = None
    ordinary_rent: bool = False
    landlord_registered: bool | None = None


class Run(BaseModel):
    run: int  # the scenario run the page loaded; a tab left open across Reset gets 409


class Reply(Run):
    text: str


class EwayDraft(BaseModel):
    bill_id: str = Field(min_length=1, max_length=40)
    hsn: str = Field("", max_length=60)
    vehicle_no: str = Field(max_length=20)
    from_pin: str = Field(max_length=10)
    to_pin: str = Field(max_length=10)
    distance_km: int = Field(ge=0, le=100000)
    generate_on: datetime


class ChatDraft(BaseModel):
    person: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=1000)

class ChatConfirm(BaseModel):
    token: str

class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    lang: str = "en-IN"


def compare(f: dict) -> dict | None:
    """W2 amount mismatch: the shop's bill beside what the supplier filed (GSTR-2B). Every figure is from the records."""
    if "filed_taxable" not in f:
        return None
    off = lambda a, b: abs(Decimal(a) - Decimal(b)) > AMOUNT_TOLERANCE  # noqa: E731
    filed_tax = f.get("filed_tax")  # cases saved before it was stored don't have it
    filed_inv = f.get("filed_invoice_no", f["invoice_no"])
    rows = [("Invoice number", f["invoice_no"], filed_inv, norm_inv(filed_inv) != norm_inv(f["invoice_no"])),
            ("Date", _dd(f["invoice_date"]), _dd(f["filed_date"]), f["filed_date"] != f["invoice_date"]),
            ("Taxable value", rupees(Decimal(f["taxable"])), rupees(Decimal(f["filed_taxable"])),
             off(f["filed_taxable"], f["taxable"])),
            ("GST", rupees(Decimal(f["tax"])), rupees(Decimal(filed_tax)) if filed_tax else "not stored",
             bool(filed_tax) and off(filed_tax, f["tax"]))]
    return {"rows": [{"label": lab, "bill": b, "filed": fl, "differs": d} for lab, b, fl, d in rows],
            "says": f"The supplier filed {' and '.join(filed_diffs(f))}."}


# What each workflow puts at stake, in GST credit: the label says exactly which figure it is.
STAKE = {"W1": ("tax", "GST on the portal bill"), "W2": ("at_risk", "GST at risk"),
         "W3": ("exposed_tax", "GST on exposed bills")}  # a credit note (W4) puts no credit at risk: it may reduce it


def stake(workflow: str, facts: dict) -> tuple[str, Decimal] | None:
    if workflow not in STAKE:
        return None
    key, label = STAKE[workflow]
    amount = Decimal(facts.get(key) or "0")
    return (label, amount) if amount else None


def deadlines(facts: dict, today, p=None) -> list[dict]:
    """The dates that make a W1/W2 case urgent, each from a rule card: this quarter's GSTR-3B and the s.16(4) limit."""
    if not facts.get("invoice_date") or not facts.get("period"):
        return []
    p = p or data.load_profile()
    tl = RULES.evaluate("itc.time_limit_16_4", today, invoice_date=facts["invoice_date"], check_date=today,
                        filing_scheme=p.scheme.value, state_code=p.state_code).value
    out = [("GSTR-3B for this period due", portfolio.gstr3b_due(p.scheme.value, p.state_code, facts["period"]),
            "gst.filing_calendar"),
           ("Last return that can claim this credit (s.16(4))", tl.get("claim_by") or tl["deadline"], "itc.time_limit_16_4")]
    return [{"label": label, "date": d.isoformat(), "days_left": (d - today).days, "rule": rule} for label, d, rule in out if d]


def proof() -> dict:
    """What anyone can check: the rule cards and their worked examples, measured accuracy, real vs simulated."""
    cards = [{"id": rid, "title": vs[-1].title, "versions": len(vs), "examples": sum(len(c.examples) for c in vs),
              "to_verify": any(c.verify_before_release for c in vs)} for rid, vs in sorted(RULES.cards.items())]
    runs = {}
    for name, sub in (("standard", ""), ("hard", "hard")):
        # the latest local run, else the published one (fictional bills, safe to publish)
        f = next((p for p in (ACCURACY / sub / "results.json", PUBLISHED / sub / "results.json") if p.exists()),
                 ACCURACY / sub / "results.json")
        if f.exists():
            rs = json.loads(f.read_text())
            runs[name] = {"bills": len(rs), "silent_errors": sum(r["outcome"] == "slipped through" for r in rs),
                          "caught": sum(r["outcome"] == "caught" for r in rs),
                          "fields_right": sum(v == "ok" for r in rs for v in r["fields"].values()),
                          "fields": sum(len(r["fields"]) for r in rs)}
            if (bf := f.with_name("baseline.json")).exists():  # a plain one-prompt reader on the same photos
                runs[name]["baseline_silent_errors"] = sum(r["outcome"] == "slipped through"
                                                           for r in json.loads(bf.read_text()))
    return {"cards": cards, "examples": sum(c["examples"] for c in cards), "accuracy": runs,
            "published": PUBLISHED_ACCURACY,
            "real_or_not": [{"part": a, "status": b, "how": c} for a, b, c in REAL_OR_NOT]}


class PageFiles(StaticFiles):
    """The built page. Hashed files under /assets/ never change, so they may be kept; the page, sw.js and the rest must be
    rechecked every time, or a browser guesses how long to keep them and a returning visitor sees the old site."""

    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
        return r


def make_app(lang: str = "ta-IN", channel: str = "none", live_llm: bool = False,
             classify: Callable[[str, str], str] | None = None,
             read_photo: Callable[[bytes, str], str] | None = None,
             mode: str = "demo", db: str = ":memory:", portal_app: FastAPI | None = None,
             shop: data.Shop = data.SAMPLE, send: Callable[[dict], str] | None = None,
             translate: Callable[[str, str], str] | None = None,
             ask_owner: Callable[[str, list[tuple[str, str]]], str] | None = None, client_id: int = 0,
             live_ai: bool = False, phone_send: Callable[[str, str], str] | None = None) -> FastAPI:
    """One client's workspace. `mode="real"` keeps cases in `db` across restarts and turns off the demo-only actions;
    `portal_app` gives the workspace its own simulated portal (each client needs its own); `send` delivers approved
    messages to the right person's linked chat (the product) instead of the demo chat. `live_ai` is the public
    fictional demo with the AI switched on for Ask, replies and translations only, inside a daily budget."""
    real = live_llm or channel == "telegram" or send is not None
    lv = live_ai_mod.Live(live_ai_mod.BUDGET, client_id, demo.offline_classify, demo.offline_translate) \
        if live_ai and not real else None
    classify = classify or (reply.classify if real else lv.classify if lv else demo.offline_classify)
    # the scenario's drafts are the same on every Reset, so translate each once (Reset was ~40 s)
    translate = translate or (functools.cache(language.translate) if real else lv.translate if lv else demo.offline_translate)
    if mode == "demo" and not live_llm and real:  # the fictional demo with the phone on: recordings first, so starting
        live_classify, live_translate = classify, translate  # 15 clients spends no AI call (a free tier refuses a burst)
        classify = lambda q, text: demo.offline_classify(q, text) if text in demo.SCRIPTED else live_classify(q, text)  # noqa: E731

        def translate(text: str, lang: str) -> str:
            try:
                return demo.offline_translate(text, lang)
            except LLMError:
                return live_translate(text, lang)
    read_photo = read_photo or (extract.call_claude if real else replay_sample)
    deliver = send or (shop_only(live.deliver) if channel == "telegram" else None)
    # the owner approves on their own phone: a message with Send / Don't send buttons (the demo: the demo chat)
    ask_owner = ask_owner or ((lambda text, buttons: telegram.send_buttons(text, buttons) and "the demo chat")
                              if channel == "telegram" and mode == "demo" else None)
    portal = TestClient(portal_app or mock_app)
    armed: dict = {"fault": None}  # demo stress test: the fault the next AI or channel call meets (stress.run)
    if mode == "demo":
        classify, deliver = _faulty(classify, deliver, armed)
    # demo: checkpoints in a file, one per run, so the stress test's Restart reopens real saved state
    # shortcut: the files stay in the temp folder until the machine clears it; fine for a demo's few MB
    demo_dir = tempfile.mkdtemp(prefix="vouchsafe-demo-") if mode == "demo" and db == ":memory:" else None
    lock = threading.RLock()  # one agent call at a time: page clicks and the Telegram thread share it (re-entrant:
    # a stress press holds it across the page actions it replays)
    s: dict = {"run": 0}
    saved = mode == "real" and db != ":memory:"
    known_f = Path(db).with_suffix(".cases.json")  # real mode: every case opened so far, so none is ever lost
    saved_f = Path(db).with_suffix(".saved.json")  # real mode: bill photos, case notes, the owner's yes
    photos_d = Path(db).with_suffix(".photos")  # real mode: each bill photo as the shop sent it

    def save() -> None:
        """Keep what lives outside the agent's database across a restart (call under the lock)."""
        if saved:  # written aside, then swapped in: a crash mid-write never leaves a broken file
            part = saved_f.with_suffix(".part")
            part.write_text(json.dumps({"seen": [b.model_dump(mode="json") for b in s["seen"]], "notes": s["notes"],
                                        "unread": s["unread"], "reads": s["reads"], "notices": s["notices"], "confirmed": s["confirmed"], "confirmed_by": s.get("confirmed_by"), "sales": s["sales"], "ledger_history": s["ledger_history"],
                                        "inbox": s["inbox"], "voice": s["voice"]}))
            part.replace(saved_f)

    def photo_cases() -> dict:
        """The cases the bill photos open, worked out again from the files as they are now."""
        if not s["seen"]:
            return {}
        records = data.portal_records_from_2b(shop.gstr2b())
        ids = {b.id for b in s["seen"]}
        ms = [m for m in reconcile(shop.books() + s["seen"], records, RULES, agent_cases.period_start(shop.period))
              if m.book_id in ids]
        return {c["case_id"]: c for c in agent_cases.from_matches(ms, s["seen"], records, shop.period, lang, shop,
                                                                  skipped=s["skipped"])}

    def carry_photo_cases() -> None:
        """A bill first sent as a photo and now in the register too: the photo's case, with its history, carries on
        instead of a second one for the register row."""
        before = json.loads(known_f.read_text()) if known_f.exists() else {}
        same = lambda b: (gstin.check(b.supplier_gstin_raw).gstin, norm_inv(b.invoice_no), b.doc_type)  # noqa: E731
        rows = {same(b): b.id for b in shop.books()}
        for p in s["seen"]:
            old, row = f"W2:{p.id}", rows.get(same(p))
            new = f"W2:{row}"
            if old in before and row and new not in before \
                    and (new in s["cases"] or any(x["bill_id"] == row for x in s["skipped"])):
                s["cases"].pop(new, None)
                s["cases"][old] = {**before[old], "settled": None}
                s["skipped"] = [x for x in s["skipped"] if x["bill_id"] != row]

    def new_agent() -> Agent:
        """The case engine, on this run's checkpoints (reopened after a restart, it carries on where it was)."""
        return Agent(portal, db=f"{demo_dir}/run{s['run']}.db" if demo_dir else db, classify=classify,
                     today=shop.scenario.get("today") and shop.today, translate=translate, deliver=deliver,
                     profile=shop.profile, meter_prefix=f"{client_id}:", books=lambda: shop.books() + s["seen"])

    def reset() -> None:
        if "agent" in s:
            s["agent"].close()
        s["run"] += 1
        kept = json.loads(saved_f.read_text()) if saved and saved_f.exists() else {}
        s["seen"] = [BookEntry.model_validate(b) for b in kept.get("seen", [])]  # bills from photos
        s["unread"] = kept.get("unread", [])  # photos that need a re-snap: kept so the CA sees them in the inbox
        s["notices"] = kept.get("notices", {})  # notices read: the fields read, never the page itself
        s["reads"] = kept.get("reads", {})  # per photo id: what was read from it and the checks, for the bill review
        s["photos"] = {}  # the demo's photos, in memory (real mode keeps them in photos_d)
        s["skipped"] = []  # bills not chased yet, with the reason (not late yet, or another month)
        s["cases"] = {c["case_id"]: c for c in demo.cases_for(portal, lang, shop, skipped=s["skipped"])}
        s["cases"].update(photo_cases())
        s["agent"] = new_agent()
        if saved:  # new files: earlier cases keep their history; one that is no longer a mismatch is settled, not deleted
            carry_photo_cases()
            for cid, c in (json.loads(known_f.read_text()) if known_f.exists() else {}).items():
                if cid not in s["cases"]:
                    open_now = s["agent"].view(cid)["outcome"] is None
                    s["cases"][cid] = {**c, "settled": c.get("settled") or (open_now and
                                       f"No longer a mismatch in the files uploaded on {date.today():%d-%m-%Y}.")}
                elif c.get("settled"):
                    s["cases"][cid] = {**s["cases"][cid], "settled": None}
            known_f.write_text(json.dumps(s["cases"]))
        s["voice"], s["last_error"], s["notes"] = kept.get("voice", {}), None, kept.get("notes", {})  # notes: dashboard events per case
        s["readback"], s["confirmed"] = None, kept.get("confirmed")  # last read-back shown; the hash the owner said yes to
        s["confirmed_by"] = kept.get("confirmed_by")
        s["readback_sent"] = None  # (hash, how) of the read-back last sent to the owner's phone
        s["ims_queue"] = {}  # key -> the CA's IMS choice, waiting to be pushed
        s["sales"] = kept.get("sales", {})
        s["ledger_history"] = kept.get("ledger_history", [])
        s["inbox"] = kept.get("inbox", [])
        s["chat_drafts"] = {}
        s["ask_voice"] = {}  # bounded, workspace-local cache of guarded answers
        s["asked"] = {}  # token -> (case id, approval hash): a draft sent to the owner's phone for their tap
        for c in s["cases"].values():
            s["agent"].open(c)

    def known(cid: str) -> None:
        if cid not in s["cases"]:
            raise HTTPException(404, f"No case {cid}. The scenario may have been reset: reload the page.")

    def view(cid: str) -> dict:
        """The agent's view of a case; a settled case (the new files match) waits for nothing."""
        v = s["agent"].view(cid)
        if s["cases"].get(cid, {}).get("settled"):
            v = {**v, "waiting": None, "outcome": v["outcome"] or s["cases"][cid]["settled"]}
        return v

    def status(cid: str, v: dict) -> str:
        if s["cases"].get(cid, {}).get("settled"):
            return "resolved"
        if v["waiting"]:
            return STATUS[v["waiting"]["type"]]
        if s["agent"].stuck(cid):
            return "needs_retry"
        return "declined" if (v["outcome"] or "").startswith("Owner declined") else "resolved"

    def waiting_for(cid: str, kind: str) -> dict:
        known(cid)
        w = view(cid)["waiting"]
        if not w or w["type"] != kind:
            raise HTTPException(409, f"This case has already moved on (it is not waiting for {kind.replace('_', ' ')} now). The screen is refreshed.")
        return w

    def run(fn: Callable[[], dict]) -> dict:
        try:
            out = fn()
        except (*live.ERRORS, ValueError) as e:  # a service or an agent step failed: /retry runs that step again
            s["last_error"] = str(e)
            raise HTTPException(502, f"A step failed: {e}. Press 'Try again'.") from None
        s["last_error"] = None
        return out

    def reply_case() -> str | None:
        return next((c for c in s["cases"] if (view(c)["waiting"] or {}).get("type") == "reply"), None)

    def who(request: Request) -> str:
        """Who pressed a button on the page: the signed-in CA (the sign-in layer sets this header and strips any the
        browser sent), or in the demo, the presenter playing the owner."""
        name = request.headers.get(USER_HEADER)
        return f"{name} on the dashboard" if name else "the presenter on the demo page"

    def ca_only(request: Request) -> None:
        """Every outward action (a message, a hand-off, an IMS action) is the CA's: an assistant's press is refused."""
        if request.headers.get(ROLE_HEADER, "ca") != "ca":
            raise HTTPException(403, CA_ONLY)

    def demo_only() -> None:
        if mode != "demo":
            raise HTTPException(403, "This is a demo-only action.")

    def same_run(run: int) -> None:
        if run != s["run"]:
            raise HTTPException(409, "The scenario was reset since this page loaded. Reload the page.")

    def on_button(token: str, yes: bool, by: str = "the owner on their phone (Telegram)") -> str:
        """The owner tapped Send or Don't send under a draft. Counts only if the case still waits for that exact text."""
        with lock:
            cid, sha = s["asked"].pop(token, (None, None))
            w = view(cid)["waiting"] if cid in s["cases"] else None
            if not w or w["type"] != "approval" or w["sha256"] != sha:
                return "This message changed or was already decided. Nothing was sent."
            try:
                run(lambda: s["agent"].approve(cid, yes, sha256=sha, by=by))
            except HTTPException as e:
                return f"Not sent: {e.detail}"
            return "Sent." if yes else "Not sent."

    def on_message(m: dict, case_id: str | None = None) -> None:
        """A Telegram message: the reply to `case_id`, or (the demo) to the one case waiting for one. Anything else is
        logged and ignored."""
        if m.get("type") == "button":  # the demo: the owner's tap, in the demo chat
            token, _, yes = m["data"].removeprefix("ap:0:").partition(":")
            note = on_button(token, yes == "y")
            try:
                telegram.answer_button(m["callback_id"], note)
            except telegram.TelegramError:
                log.exception("could not answer a button tap")
            return
        with lock:
            cid = case_id if case_id and (view(case_id)["waiting"] or {}).get("type") == "reply" \
                else None if case_id else reply_case()
        if cid is None:
            log.info("Telegram message with no case waiting for a reply: ignored")
            return
        try:  # download + speech-to-text outside the lock, so the page keeps refreshing meanwhile
            with meter.on_case(f"{client_id}:{cid}"):
                text = live.heard(m)
        except Exception as e:  # noqa: BLE001 - whatever it is, the listener thread must survive
            log.exception("reading a Telegram reply failed")
            s["last_error"] = f"Reply to {cid} not read: {e}"
            return
        with lock:
            if (view(cid)["waiting"] or {}).get("type") != "reply":  # reset, settled or answered meanwhile
                log.info("case %s no longer waits for a reply: ignored", cid)
                return
            try:
                if m["type"] == "audio":
                    s["voice"].setdefault(cid, []).append(text)
                s["agent"].answer(cid, text)
                save()
                s["last_error"] = None
            except Exception as e:  # noqa: BLE001 - e.g. the LLM is busy; the page offers "Try again"
                log.exception("answering %s failed", cid)
                s["last_error"] = f"Reply to {cid} not read: {e}"

    def phone_inbox(person: str, label: str, message: dict, reader=None) -> bool:
        """Retain a linked phone's unassigned text/voice without treating it as invoice evidence."""
        if message.get("type") not in ("text", "audio"):
            return False
        key = hashlib.sha256(f"{message.get('from')}:{message.get('id')}".encode()).hexdigest()
        with lock:
            if any(r["id"] == key for r in s["inbox"]):
                return True
        try:
            text = (reader(message) if reader else live.heard(message)).strip()[:4000]
        except live.ERRORS:
            return False
        if not text:
            return False
        with lock:
            if any(r["id"] == key for r in s["inbox"]):
                return True
            s["inbox"].append({"id": key, "person": person, "label": label, "text": text,
                               "direction": "reply", "source": "simulated phone text" if message.get("simulated") else ("phone voice" if message["type"] == "audio" else "phone text"),
                               "at": datetime.now().astimezone().isoformat()})
            save()
        return True

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if channel == "telegram":
            threading.Thread(target=telegram.poll, args=(on_message,), daemon=True).start()
        yield

    app = FastAPI(title="Vouchsafe CA workspace (SIMULATED)", lifespan=lifespan)
    demo_day = shop.scenario.get("today") and shop.today  # a demo's history is on its own date; None in the product

    def note(case_id: str, kind: str, text: str) -> None:
        """Something that came in for a case without moving it on (e.g. a supplier's message): kept in its history."""
        with lock:
            s["notes"].setdefault(case_id, []).append(stamp(kind, text, demo_day))
            save()

    app.state.phone_inbox = phone_inbox
    app.state.on_message = on_message
    app.state.on_button = on_button
    app.state.note = note
    app.state.lock = lock
    app.state.scenario = s
    app.state.today = lambda: [({**(v := view(cid)), "facts": v["facts"] or c["facts"],  # for the Today page
                                 "timeline": v["timeline"] + s["notes"].get(cid, [])}, status(cid, v), s["voice"].get(cid, []))
                               for cid, c in s["cases"].items()]
    reset()

    @app.middleware("http")
    async def simulated(request, call_next):
        r = await call_next(request)
        r.headers["X-Simulated"] = "true"
        return r

    @app.get("/api/mode")
    def get_mode():
        return {"mode": mode}

    @app.get("/api/clients")
    def clients():
        return [{"name": shop.profile.trade_name, "active": True}, *({"name": n, "active": False} for n in SAMPLES)]

    @app.get("/api/portfolio")
    def demo_portfolio():
        """The demo CA's clients: the sample shop, live, and fictional others with fixed statuses."""
        demo_only()
        with lock:
            cases_now = app.state.today()
            mine = portfolio.row(shop.profile.trade_name or shop.profile.legal_name, [st for _, st, _ in cases_now],
                                 shop.profile.scheme.value, shop.profile.state_code, shop.period, shop.today,
                                 [v["workflow"] for v, _, _ in cases_now], lang=lang, sample=False, open=True, link="#cases")
        rows = portfolio.ranked([mine] + portfolio.sample_clients(shop.period, shop.today))
        return {"today": shop.today.isoformat(), "clients": rows, **portfolio.board(rows)}

    @app.get("/api/today")
    def demo_today():
        """The demo CA's morning: the sample shop's cases in full, the fictional clients counted."""
        demo_only()
        with lock:
            cases_now = app.state.today()
            mine = portfolio.row(shop.profile.trade_name or shop.profile.legal_name, [st for _, st, _ in cases_now],
                                 shop.profile.scheme.value, shop.profile.state_code, shop.period, shop.today,
                                 [v["workflow"] for v, _, _ in cases_now], lang=lang, sample=False, open=True, link="#cases")
        rows = portfolio.ranked([mine] + portfolio.sample_clients(shop.period, shop.today))
        return today_page.build(rows, [(mine, cases_now)], shop.today)

    def claim_by(f: dict):
        d = next((x for x in deadlines(f, today_here(), shop.profile) if x["rule"] == "itc.time_limit_16_4"), None)
        return date.fromisoformat(d["date"]) if d else None

    @app.get("/api/cases")
    def cases():
        with lock:
            m, rows = money(), []
            for cid, c in s["cases"].items():
                v = view(cid)
                f = v["facts"] or c["facts"]
                st = status(cid, v)
                sk = None if st in ("resolved", "declined") else stake(c["workflow"], f)  # a closed case risks nothing
                if sk and cid in m["stake_by_case"]:
                    sk = (sk[0], m["stake_by_case"][cid])  # the same figure the totals add up (credit.py)
                rows.append({"case_id": cid, "workflow": c["workflow"], "status": st, "outcome": v["outcome"],
                             "title": f"{f.get('supplier', f['ctin'])} {f.get('invoice_no', '')}".strip(),
                             "stake": {"label": sk[0], "amount": rupees(sk[1])} if sk else None,
                             "stake_amount": sk[1] if sk else None, "claim_by": claim_by(f),
                             # other bills whose draft is this exact message: one answer covers them all
                             "also": [s["cases"][o]["facts"]["invoice_no"] for o in s["agent"].shared(cid) if o in s["cases"]]})
            p = shop.profile
            rows = [{k: v for k, v in r.items() if k not in ("stake_amount", "claim_by")} for r in priority.order(
                rows, portfolio.gstr3b_due(p.scheme.value, p.state_code, shop.period), today_here())]
            return {"cases": rows, "readiness": {"resolved": sum(r["status"] == "resolved" for r in rows),
                                                 "total": len(rows)},
                    "at_stake": rupees(m["at_stake"]) if m["at_stake"] else None,
                    "at_stake_parts": {"held": rupees(p["held"]["gst"]), "held_bills": p["held"]["bills"],
                                       "portal_only": rupees(p["portal_only"]["gst"]),
                                       "portal_bills": p["portal_only"]["bills"], "cases": len(m["stake_by_case"])}
                    if (p := m["at_stake_parts"]) and m["at_stake"] else None,
                    "not_chased": s["skipped"],
                    "channel": channel, "lang": lang, "mode": mode, "last_error": s["last_error"], "run": s["run"],
                    "llm": llm.LAST if real else None}

    @app.post("/api/cases/{cid:path}/approve")
    def approve(cid: str, body: Approval, request: Request):
        ca_only(request)
        with lock:
            w = waiting_for(cid, "approval")
            if body.sha256 != w["sha256"]:
                raise HTTPException(409, "The text changed since you saw it. Look again before approving.")
            return run(lambda: s["agent"].approve(cid, body.approve, sha256=body.sha256, by=who(request),
                                                     by_hand=body.by_hand and w["action"] == "message"))

    @app.post("/api/cases/{cid:path}/decide")
    def decide(cid: str, body: Decision, request: Request):
        ca_only(request)
        with lock:
            w = waiting_for(cid, "ca_decision")
            if body.sha256 != w["sha256"]:
                raise HTTPException(409, "The case changed since you saw it. Look again before deciding.")
            ans = {**body.model_dump(), "by": who(request)}
            why = ca_problem(w, ans)
            if why:  # the CA's input; a failure inside the agent below is a 502 with "Try again" instead
                raise HTTPException(422, why)
            v = run(lambda: s["agent"].answer(cid, ans))
            if v["timeline"][-1]["kind"] == "ims.save_failed":
                s["last_error"] = f"The portal refused the IMS save for {cid}: {v['timeline'][-1]['summary']}"
                raise HTTPException(502, f"The portal refused the IMS save ({v['timeline'][-1]['summary']}). "
                                         "The case is back with you.")
            return v

    @app.post("/api/cases/{cid:path}/reply")
    def typed_reply(cid: str, body: Reply, request: Request):
        with lock:
            same_run(body.run)
            waiting_for(cid, "reply")
            if request.headers.get(USER_HEADER):  # the CA typed what the shop said: the history says so, and who
                s["notes"].setdefault(cid, []).append(stamp("reply.typed", f"Reply typed in by {who(request)}", demo_day))
                save()
            out = run(lambda: s["agent"].answer(cid, body.text))
            if lv and body.text not in demo.SCRIPTED:  # the history says who read a reply the script doesn't know
                s["notes"].setdefault(cid, []).append(stamp("reply.read_by", f"Read by {lv.who}", demo_day))
                save()
            return out

    @app.post("/api/cases/{cid:path}/day")
    def day(cid: str, body: Run):
        demo_only()
        with lock:
            same_run(body.run)
            waiting_for(cid, "event")
            return run(lambda: demo.day_passes(s["agent"], portal, cid))

    @app.post("/api/cases/{cid:path}/ask-owner")
    def ask_owner_route(cid: str, request: Request):
        """Send the draft waiting for approval to the owner's phone, with Send / Don't send buttons."""
        ca_only(request)
        if ask_owner is None:
            raise HTTPException(409, "The owner's phone isn't connected: switch on Telegram and link the owner on "
                                     "the People page.")
        with lock:
            w = waiting_for(cid, "approval")
            token = secrets.token_urlsafe(6)
            s["asked"][token] = (cid, w["sha256"])
            f = view(cid)["facts"] or s["cases"][cid]["facts"]
        head = f"Vouchsafe has drafted this {'message to ' + w['to'] if w['action'] == 'message' else w['action'].replace('_', ' ')}. Send it?"
        body = "\n\n".join(x for x in (head, w["text"], w.get("text_en") if w.get("text_en") != w["text"] else None) if x)
        try:
            how = ask_owner(body, [("✅ Send", f"ap:{client_id}:{token}:y"), ("❌ Don't send", f"ap:{client_id}:{token}:n")])
        except live.ERRORS as e:
            with lock:
                s["asked"].pop(token, None)
            raise HTTPException(502, f"Could not reach the owner's phone: {e}. Press it again.") from None
        note(cid, "owner.asked", f"Sent to the owner's phone for approval ({how})")
        return {"asked": True, "how": how, "for": f.get("supplier")}

    @app.post("/api/cases/{cid:path}/check")
    def check_again(cid: str, body: Run):
        """Look at the portal again for a case waiting on the supplier (each look counts towards the hand-off)."""
        with lock:
            same_run(body.run)
            waiting_for(cid, "event")
            return run(lambda: s["agent"].answer(cid, {"type": "checked"}))

    @app.post("/api/cases/{cid:path}/retry")
    def retry(cid: str):
        with lock:
            known(cid)
            if not s["agent"].stuck(cid):
                raise HTTPException(409, "Nothing failed on this case.")
            s["last_error"] = None
            return run(lambda: s["agent"].retry(cid))

    @app.get("/api/cases/{cid:path}/guard-test")
    def guard_test(cid: str):
        """Stage demo: change one amount in the waiting text and show the number guard blocking it. Changes nothing."""
        demo_only()
        with lock:
            w = waiting_for(cid, "approval")
            out = guard_demo(w, s["agent"].view(cid)["facts"] or s["cases"][cid]["facts"])
        if out is None:
            raise HTTPException(409, "This message has no amount to change.")
        return out

    def stress_view(cid: str) -> dict:
        with lock:
            v = view(cid)
            return {**v, "status": status(cid, v), "timeline": v["timeline"] + s["notes"].get(cid, [])}

    @app.get("/api/stress/{cid:path}")
    def stress_buttons(cid: str):
        """The demo's "Try to break it" buttons that make sense for this case now."""
        if mode != "demo":
            raise HTTPException(404, "Not found")
        with lock:
            known(cid)
        return {"buttons": stress.available(stress_view(cid)), "simulated": True}

    @app.post("/api/stress/{cid:path}")
    def stress_press(cid: str, body: StressPress, request: Request):
        """Make one fault happen on this case (SIMULATED) and show what caught it and how the agent recovered."""
        if mode != "demo":
            raise HTTPException(404, "Not found")
        def locked(fn: Callable[[], dict]) -> dict:
            with lock:
                return fn()

        def restart() -> None:
            with lock:
                s["agent"].close()
                s["agent"] = new_agent()

        def facts() -> dict:
            with lock:
                return view(cid)["facts"] or s["cases"][cid]["facts"]

        ctx = stress.Ctx(
            view=lambda: stress_view(cid),
            reply=lambda text: typed_reply(cid, Reply(text=text, run=s["run"]), request),
            approve=lambda sha: approve(cid, Approval(approve=True, sha256=sha), request),
            decide=lambda ans: decide(cid, Decision(**ans), request),
            day_passed=lambda: locked(lambda: run(lambda: s["agent"].answer(cid, {"type": "day_passed"}))),  # no filing
            refuse_next_save=lambda on=True: portal.post("/mock-gstn/events/refuse-next-save",
                                                         params={"on": str(on).lower()}).raise_for_status(),
            restart=restart, facts=facts, note=lambda text: note(cid, "stress.simulated", text))
        with lock:  # validate and run against the same state
            known(cid)
            if body.fault not in {b["id"] for b in stress.available(stress_view(cid))}:
                raise HTTPException(409, "This test no longer fits the current case step.")
            return stress.run(body.fault, ctx, lambda f: armed.update(fault=f))

    @app.get("/api/cases/{cid:path}/history")
    def history(cid: str):
        """The case's history as a chain: each event carries the hash of the one before, so changing any earlier event
        changes the fingerprint at the end. Print or note the fingerprint to prove later the history wasn't edited."""
        with lock:
            known(cid)
            v = view(cid)
            events = v["timeline"] + s["notes"].get(cid, [])
        prev, chained = "0" * 64, []
        for e in sorted(events, key=lambda e: e["at"]):
            h = hashlib.sha256((prev + json.dumps(e, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()
            chained.append({**e, "prev": prev, "hash": h})
            prev = h
        return {"case_id": cid, "outcome": v["outcome"], "events": chained, "fingerprint": prev,
                "how": "sha256(previous hash + the event as sorted JSON), starting from 64 zeros"}

    @app.get("/api/cases/{cid:path}/trace")
    def trace_case(cid: str):
        """Trace this bill: the case from the bill to the audit trail, each step with its source (no AI)."""
        with lock:
            known(cid)
            books, records, matches, _ = snapshot()
            v, c = view(cid), s["cases"][cid]
            facts = v["facts"] or c["facts"]
            itc = reconcile_api.itc_table(money())
            mine = {x["invoice_no"] for row in itc for x in row["list"] if x["case_id"] == cid}
            ids = {cid.split(":", 1)[1]} if c["workflow"] == "W2" else set()
            bills = [b for b in books if b.id in ids or (c["workflow"] == "W3" and b.invoice_no in mine)]
            keys = {m.portal_key for m in matches if m.book_id in {b.id for b in bills} and m.portal_key}
            if c["workflow"] == "W1":
                keys = {cid.split(":", 1)[1]}  # a W1 case is named after its GSTR-2B record
            filed = [r for r in records if key(r) in keys]
            return {"case_id": cid, "workflow": c["workflow"], "facts": facts, "status": status(cid, v),
                    "steps": trace.steps(cid, c["workflow"], facts, v["timeline"] + s["notes"].get(cid, []), bills,
                                         filed, set(s["reads"]), itc)}

    @app.get("/api/cases/{cid:path}")
    def one(cid: str, request: Request):
        with lock:
            known(cid)
            v = view(cid)
            rules = [{"id": r, "title": (card := RULES.get(r, shop.today)).title, "citations": card.citations}
                     for r in RULE_IDS[s["cases"][cid]["workflow"]]]
            facts = v["facts"] or s["cases"][cid]["facts"]
            also = [s["cases"][c]["facts"]["invoice_no"] for c in s["agent"].shared(cid) if c in s["cases"]]
            return {**v, "facts": facts, "status": status(cid, v), "run": s["run"], "also": also,
                    "can_approve": request.headers.get(ROLE_HEADER, "ca") == "ca",  # else the page offers no such button
                    "timeline": v["timeline"] + s["notes"].get(cid, []),
                    "voice_replies": s["voice"].get(cid, []), "rules": rules,
                    "deadlines": deadlines(facts, shop.today, shop.profile) if v["workflow"] in ("W1", "W2") else [],
                    # a CA's usual advice while the supplier hasn't reported the bill; advice only, nothing is paid
                    "hold": rupees(Decimal(facts["at_risk"])) if v["workflow"] == "W2" and not v["outcome"] else None,
                    "compare": compare(facts) if v["workflow"] == "W2" else None}

    @app.post("/api/bills")
    async def add_bill(request: Request, recorded_sample: bool = False):
        """A bill photo: read it, check it, match it. A bill the supplier hasn't reported opens a W2 case."""
        if recorded_sample:
            demo_only()
        media_type = request.headers.get("content-type", "").split(";")[0]
        if media_type not in extract.MEDIA_TYPES.values():
            raise HTTPException(415, "Send a PNG, JPEG or WebP photo, or a PDF.")
        image = await request.body()
        if not image or len(image) > MAX_PHOTO:
            raise HTTPException(413, "The photo is empty or over 10 MB.")
        # the photo's own file name, so a failed read can be found and sent again (display only; never a path)
        filename = unquote(request.headers.get("x-filename", "")).replace("/", "_").replace("\\", "_")[:120] or None
        with lock:
            run_now, seen = s["run"], list(s["seen"])
        try:  # the vision call takes seconds: outside the lock, so the page keeps refreshing
            with meter.on_case(f"{client_id}:bill photos"):
                result = ca_queue.process(image, media_type, call=replay_sample if recorded_sample else read_photo,
                                          seen=seen, shop=shop)
        except llm.LLMError as e:
            raise HTTPException(502, f"Could not read the photo: {e}") from None
        with lock:
            same_run(run_now)
            opened = matched = None
            skipped: list[dict] = []
            at = date.today().isoformat() if mode == "real" else shop.today.isoformat()
            pid = f"IMG{len(s['seen']) + 1:03d}" if result.bill else f"U{len(s['unread']) + 1:03d}"
            if result.bill:
                n = len(s["seen"]) + 1
                while pid in s["reads"] or any(b.id == pid for b in s["seen"]):
                    n += 1
                    pid = f"IMG{n:03d}"
            s["reads"][pid] = {"at": at, "media_type": media_type, "read": result.read.model_dump(),
                               "einvoice": result.einvoice, "filename": filename}
            if saved:
                photos_d.mkdir(exist_ok=True)
                (photos_d / pid).write_bytes(image)
            else:  # the public demo keeps only the latest photos in memory, so visitors can't fill it up
                s["photos"][pid] = image
                while len(s["photos"]) > DEMO_PHOTOS:
                    s["photos"].pop(next(iter(s["photos"])))
            if not result.bill:
                s["unread"].append({"at": at, "id": pid, "filename": filename,  # the failed check, in its own words
                                    "issue": result.queue[0].reason if result.queue else "Some fields were unclear"})
            if result.bill:
                result.bill.id = pid  # another photo may have landed meanwhile
                for m in result.matches:
                    m.book_id = result.bill.id
                for q in result.queue:
                    q.bill_id = result.bill.id
                s["seen"].append(result.bill)
                portal_records = data.portal_records_from_2b(shop.gstr2b())
                for c in agent_cases.from_matches(result.matches, [result.bill], portal_records, shop.period, lang, shop,
                                                  skipped=skipped):
                    s["cases"][c["case_id"]] = c
                    s["agent"].open(c)
                    opened = c["case_id"]
                s["skipped"] += skipped
                matched = next((f"W1:{m.portal_key}" for m in result.matches
                                if m.portal_key and f"W1:{m.portal_key}" in s["cases"]), None)
                if matched:  # the late bill: the W1 case's own history says it came
                    s["notes"].setdefault(matched, []).append(stamp(
                        "bill.received", f"Bill photo {result.bill.id} received and matched to this invoice", demo_day))
            s["reads"][pid]["rows"] = [q.model_dump(mode="json") for q in result.queue]
            s["reads"][pid]["checklist"] = result.checks
            save()
            if result.bill and saved:
                known_f.write_text(json.dumps(s["cases"]))
            return {"read": {k: getattr(result.read, k) and getattr(result.read, k).model_dump()
                             for k in extract.FIELDS},
                    "bill_id": result.bill.id if result.bill else None, "photo_id": pid,
                    "rows": [q.model_dump(mode="json") for q in result.queue], "case_id": opened,
                    "not_chased": skipped[0]["why"] if skipped else None, "einvoice": result.einvoice,
                    "matched_case": matched}

    def ims_saved() -> dict[str, dict]:
        """Each IMS record's state on the (simulated) portal, by key: what a credit note's effect follows."""
        r = portal.get("/mock-gstn/ims", params={"gstin": shop.profile.gstin, "rtnprd": shop.period})
        r.raise_for_status()
        return {x["key"]: x for x in r.json()["records"]}

    def w4_open(k: str) -> bool:
        """A credit note whose W4 case is still open: decided on the case, not on the IMS board."""
        return f"W4:{k}" in s["cases"] and not view(f"W4:{k}")["outcome"]

    def readback_en() -> str:
        """The English read-back for the cases as they stand now (call under the lock)."""
        books = shop.books() + s["seen"]
        records = data.portal_records_from_2b(shop.gstr2b())
        matches = reconcile(books, records, RULES, agent_cases.period_start(shop.period))
        views = [{**(v := view(cid)), "facts": v["facts"] or c["facts"], "workflow": c["workflow"]}
                 for cid, c in s["cases"].items()]
        return readback.draft(shop.period, matches, {b.id: b for b in books}, views, s["skipped"],
                              {key(p): p for p in records}, ims_saved())[0]

    @app.get("/api/readback")
    def get_readback(request: Request):
        """What the CA is preparing to file, in the owner's language, for the owner to confirm."""
        with lock:
            text, run_now = readback_en(), s["run"]
        with meter.on_case(f"{client_id}:read-back"):
            rb = readback.in_language(text, lang, translate)  # translation outside the lock: it can take seconds
        with lock:
            same_run(run_now)
            s["readback"] = rb
            return {**readback_view(), "voice_id": issue_voice(rb["text"], rb["lang"], request)}

    def readback_view() -> dict:
        rb, sent = s["readback"], s["readback_sent"]
        return {**rb, "confirmed": rb["sha256"] == s["confirmed"],
                "confirmed_by": s.get("confirmed_by") if rb["sha256"] == s["confirmed"] else None,
                "sent": sent[1] if sent and sent[0] == rb["sha256"] else None}

    def shown_readback(sha256: str) -> dict:
        """The read-back the page showed, if it still holds for the cases as they are now (call under the lock)."""
        rb = s["readback"]
        if not rb or sha256 != rb["sha256"] or readback_en() != (rb["text_en"] or rb["text"]):
            raise HTTPException(409, "The read-back changed since it was shown. Open it again first.")
        return rb

    @app.post("/api/readback/send")
    def send_readback(body: Confirm, request: Request):
        """The CA sends the read-back to the owner's phone: text plus a voice note, in the owner's language."""
        ca_only(request)
        with lock:
            rb, run_now = shown_readback(body.sha256), s["run"]
        try:  # speech and sending take seconds: outside the lock
            how = deliver({"to": "owner", "lang": rb["lang"], "text": rb["text"], "voice": True}) if deliver \
                else "simulated channel"
        except live.ERRORS as e:
            raise HTTPException(502, f"Could not send the read-back: {e}. Press it again.") from None
        with lock:
            same_run(run_now)
            s["readback_sent"] = (rb["sha256"], how)
            return readback_view()

    @app.post("/api/readback/confirm")
    def confirm_readback(body: Confirm, request: Request):
        """The owner's yes, recorded by whoever pressed it on this page (the owner's own phone is the next step)."""
        with lock:
            s["confirmed"] = shown_readback(body.sha256)["sha256"]
            s["confirmed_by"] = who(request)
            save()
            return readback_view()

    def owner_cards(want: str) -> dict:
        """The owner's cards in `want`, from the cases as they stand."""
        if want not in language.LANGUAGES:
            raise HTTPException(422, f"Unknown language {want}.")
        with lock:
            books = shop.books() + s["seen"]
            matches = reconcile(books, data.portal_records_from_2b(shop.gstr2b()), RULES,
                                agent_cases.period_start(shop.period))
            views = [{**(v := view(cid)), "facts": v["facts"] or c["facts"], "workflow": c["workflow"], "case_id": cid}
                     for cid, c in s["cases"].items()]
            approvals = [(v["case_id"], v["waiting"]) for v in views
                         if (w := v["waiting"]) and w["type"] == "approval" and w.get("approver") != "CA"]
            by_gstin = {p.ctin: p.trdnm for p in data.portal_records_from_2b(shop.gstr2b())}
            cards = owner.status(shop.period, matches, {b.id: b for b in books}, views, shop.profile,
                                 shop.today if mode == "demo" else date.today(), approvals,
                                 readback_view() if s["readback"] else None, by_gstin)
        with meter.on_case(f"{client_id}:read-back"):
            return owner.in_language(cards, want, translate)  # outside the lock: live translation takes seconds

    app_lang = lang  # the saved language; endpoints that take ?lang= shadow `lang`

    @app.get("/api/owner")
    def get_owner(request: Request, lang: str = lang):
        """What the shop owner sees on their phone: a few status cards in the language they picked."""
        got = owner_cards(lang)
        for c in got["cards"]:
            if c["id"] == "morning":
                c["sha256"] = owner.note_sha(c)
        return {**got, "audio": real, "lang": lang, "saved_lang": app_lang,
                "can_send": request.headers.get(ROLE_HEADER, "ca") == "ca"}  # only the CA's click sends from this page

    @app.post("/api/owner/note")
    def send_owner_note(body: NoteSend, request: Request):
        """The CA sends the morning note to the owner's phone, in the owner's language."""
        ca_only(request)
        card = next(c for c in owner_cards(body.lang)["cards"] if c["id"] == "morning")
        text = owner.note_text(card)
        if body.sha256 != owner.note_sha(card):
            raise HTTPException(409, "The note changed since you saw it. Look again before sending.")
        try:  # speech and sending take seconds: outside the lock
            how = deliver({"to": "owner", "lang": card["lang"], "text": text, "voice": True}) if deliver \
                else "simulated channel"
        except live.ERRORS as e:
            raise HTTPException(502, f"Could not send the note: {e}. Press it again.") from None
        note("OWNER", "ca.note_sent", f"Morning note sent to the owner's phone ({how})")
        return {"sent": how}

    @app.get("/api/owner/speak")
    def speak_owner(card: str, lang: str = lang):
        """One card read aloud (Sarvam). Offline there is no audio: the page shows the words only."""
        if not real:
            raise HTTPException(404, "Offline: transcript only.")
        found = next((c for c in owner_cards(lang)["cards"] if c["id"] == card), None)
        if not found:
            raise HTTPException(404, "That card is gone. Reload the page.")
        try:
            with meter.on_case(f"{client_id}:read-back"):
                audio = voice.speak(*owner.spoken(found))
        except live.ERRORS as e:
            raise HTTPException(502, f"Could not read it aloud: {e}") from None
        return Response(audio, media_type="audio/ogg")

    def snapshot():
        """The files and cases as they stand now, for the data pages (call under the lock)."""
        books = shop.books() + s["seen"]
        records = data.portal_records_from_2b(shop.gstr2b())
        matches = reconcile(books, records, RULES, agent_cases.period_start(shop.period))
        views = {cid: view(cid) for cid in s["cases"]}
        return books, records, matches, views

    def today_here() -> date:
        return shop.today if mode == "demo" else date.today()

    def money() -> dict:
        """Every money total for the cases as they stand now: `credit.breakdown` (call under the lock)."""
        books, records, matches, vs = snapshot()
        views = [{**v, "facts": v["facts"] or s["cases"][cid]["facts"], "workflow": s["cases"][cid]["workflow"]}
                 for cid, v in vs.items()]
        open_ids = {cid for cid, v in vs.items() if status(cid, v) not in ("resolved", "declined")}
        return credit.breakdown(matches, {b.id: b for b in books}, {key(p): p for p in records}, views,
                                agent_cases.period_start(shop.period), open_ids, ims_saved())

    def ask_context() -> dict:
        """What Ask may answer from: this client's cases, claimable credit, missing bills and due date (under the lock)."""
        books, records, matches, vs = snapshot()
        views = [{**v, "facts": v["facts"] or s["cases"][cid]["facts"], "workflow": s["cases"][cid]["workflow"]}
                 for cid, v in vs.items()]
        m, rows = money(), []
        for v in views:
            cid, f, st = v["case_id"], v["facts"], status(v["case_id"], v)
            closed = st in ("resolved", "declined")
            rows.append({"case_id": cid, "title": f"{f.get('supplier', f['ctin'])} {f.get('invoice_no', '')}".strip(),
                         "supplier": f.get("supplier"), "invoice_no": f.get("invoice_no"), "status": st,
                         "reason": (v["outcome"] or "Closed.") if closed else today_page.reason(v, st),
                         "href": today_page.link(client_id, cid),
                         "stake": None if closed or not (sk := stake(v["workflow"], f))
                         else (sk[0], m["stake_by_case"].get(cid, sk[1]))})
        missing = [{"supplier": r["supplier"], "invoice_no": r["books"]["invoice_no"], "tax": Decimal(r["books"]["tax"]),
                    "case_id": r["case_id"]} for r in reconcile_api.rows(books, records, matches, s["cases"])
                   if r["status"] == MatchStatus.MISSING_IN_2B.value]
        return assistant.context(shop.period, today_here(), rows, (m["ready"]["gst"], m["ready"]["bills"]),
                                 missing, owner.return_due(shop.period, shop.profile), m["at_stake_parts"])

    @app.post("/api/transcribe")
    async def transcribe_voice(request: Request):
        """Voice typing for browsers without their own speech service: a short recording in, its words out. Never answers."""
        kind = request.headers.get("content-type", "").split(";")[0]
        if not kind.startswith("audio/"):
            raise HTTPException(415, "Send an audio recording.")
        audio = await request.body()
        if not audio or len(audio) > 1_500_000:
            raise HTTPException(413, "The recording is empty or too long. Keep it under about 12 seconds.")
        if not (real or lv is not None):  # the offline demo has no speech key to spend
            raise HTTPException(503, "Voice typing isn't available here. Type instead.")
        if not real and not lv.budget.take(client_id):
            raise HTTPException(429, "The demo's voice allowance for today is used. Type instead.")
        try:
            with meter.on_case(f"{client_id}:voice typing"):
                words, _ = voice.transcribe(audio, kind)
        except live.ERRORS:
            raise HTTPException(502, "Could not turn the recording into text. Type instead.") from None
        return {"text": words.strip()}

    @app.post("/api/ask")
    def ask(body: Ask, request: Request):
        """A question about this client's month, answered from the figures above; never files, pays or sends."""
        if body.lang not in language.LANGUAGES:
            raise HTTPException(422, "Unknown language.")
        with lock:
            ctx, run_now = ask_context(), s["run"]
        note, by = None, "keyword match"
        spend = real or (lv is not None and lv.budget.take(client_id))
        try:
            out = live_ai_mod.Live._run(assistant.answer, body.question, ctx, True) if lv and spend \
                else assistant.answer(body.question, ctx, live=spend)
            if spend:
                by = f"{llm.LAST or 'the AI'}: it only picked the question; Vouchsafe wrote the answer from its own figures"
        except llm.LLMError:  # no key or the AI is busy: the keyword match still answers the common questions
            out = assistant.answer(body.question, ctx, live=False)
            note, by = (None, "keyword match (AI busy)") if lv else ("The AI was not reachable; matched by keywords.", by)
        else:
            if lv is not None and not spend:
                by = "keyword match (AI limit reached today)"
        if body.lang != "en-IN":
            try:
                t = translate(out["text"], body.lang)
                if not guard.same_figures(out["text"], t):
                    raise llm.LLMError("translation changed a figure")
                out = {**out, "text": t, "english": out["text"]}
            except llm.LLMError:
                note = "Shown in English: the AI is busy or its limit for today is reached." if lv else "Shown in English: this translation needs the live AI."
        actual_lang = body.lang if "english" in out else "en-IN"
        with lock:
            same_run(run_now)
            voice_id = issue_voice(out["text"], actual_lang, request)
        return {**out, "lang": actual_lang, "note": note, "live": real or spend, "voice_id": voice_id,
                **({"answered_by": by} if lv else {})}

    def issue_voice(text: str, actual_lang: str, request: Request) -> str | None:
        """Store only server-produced text from an existing checked result, never client-supplied prose."""
        if not (real or lv is not None) or not 0 < len(text) <= voice.MAX_CHARS or actual_lang not in voice.TTS_LANGS:
            return None
        with lock:
            cache = s["ask_voice"]
            while len(cache) >= 16:
                del cache[next(iter(cache))]
            token = secrets.token_urlsafe(24)
            cache[token] = {"text": text, "lang": actual_lang, "user": request.headers.get(USER_HEADER),
                            "audio": None, "busy": False}
            return token

    @app.post("/api/ask/audio/{token}")
    def ask_audio(token: str, request: Request):
        """Read exactly the guarded answer aloud, never arbitrary text or a new decision."""
        with lock:
            entry = s["ask_voice"].get(token)
            if not entry or entry["user"] != request.headers.get(USER_HEADER):
                raise HTTPException(404, "This answer has expired. Ask again or read the transcript.")
            if entry["audio"] is not None:
                return Response(entry["audio"], media_type="audio/ogg", headers={"Cache-Control": "no-store"})
            if entry["busy"]:
                raise HTTPException(409, "Audio is being prepared. Try again.")
            if not real and (lv is None or not lv.budget.take(client_id)):
                raise HTTPException(429, "The demo voice allowance is used. Read the transcript instead.")
            entry["busy"] = True
        try:
            with meter.on_case(f"{client_id}:ask voice"):
                audio = voice.speak(entry["text"], entry["lang"])
            if not audio or len(audio) > 2_000_000:
                raise voice.VoiceError("Invalid audio response")
        except live.ERRORS:
            raise HTTPException(502, "Voice is unavailable. Read the transcript instead.") from None
        else:
            with lock:
                if s["ask_voice"].get(token) is not entry:
                    raise HTTPException(404, "This answer has expired.")
                entry["audio"] = audio
        finally:
            with lock:
                entry["busy"] = False
        return Response(audio, media_type="audio/ogg", headers={"Cache-Control": "no-store"})

    def ledger_log(action: str, entry: dict, request: Request) -> None:
        s["ledger_history"].append({"action": action, "entry": entry, "by": who(request),
                                    "at": datetime.now().astimezone().isoformat()})

    def ledger_view() -> dict:
        books, _, matches, _ = snapshot()
        statuses = {m.book_id: m.status.value for m in matches if m.book_id}
        purchases = [ledger.purchase(b, match=statuses.get(b.id), manual_intake=b.id.startswith("M-")) for b in books]
        sales = [r for r in s["sales"].values() if not r.get("void")]
        return {"purchases": purchases, "sales": sales, "purchase_totals": ledger.totals(purchases),
                "sales_totals": ledger.totals(sales), "history": s["ledger_history"], "period": shop.period}

    @app.get("/api/ledger")
    def get_ledger():
        with lock:
            return ledger_view()

    def check_ledger_item(body: ledger.Entry, purchase=False):
        if body.invoice_date.strftime("%m%Y") != shop.period:
            raise HTTPException(422, "Enter an invoice from this workspace's period.")
        if body.gstin:
            g = gstin.check(body.gstin)
            if not g.valid or g.gstin != body.gstin:
                raise HTTPException(422, "GSTIN must match the printed, valid GSTIN exactly.")
        elif purchase:
            raise HTTPException(422, "A purchase must have a supplier GSTIN.")
        if body.igst and (body.cgst or body.sgst):
            raise HTTPException(422, "IGST and local tax cannot be entered together.")
        if body.cgst != body.sgst:
            raise HTTPException(422, "Check the CGST and SGST amounts.")
        if abs(body.igst + body.cgst + body.sgst - body.taxable * body.rate / 100) > Decimal("1"):
            raise HTTPException(422, "Tax and taxable value do not agree with the entered rate.")

    @app.post("/api/ledger/sales")
    def create_sale(body: ledger.Entry, request: Request):
        ca_only(request)
        check_ledger_item(body)
        with lock:
            if any(r["invoice_no"].casefold() == body.invoice_no.casefold() and r["doc_type"] == body.doc_type.value
                   and not r.get("void") for r in s["sales"].values()):
                raise HTTPException(409, "That sales document is already recorded.")
            sid = "S-" + secrets.token_hex(8)
            r = ledger.row(body, id=sid, version=1, source="manual")
            s["sales"][sid] = r
            ledger_log("sale added", r, request)
            save()
            return r

    @app.put("/api/ledger/sales/{sid}")
    def update_sale(sid: str, body: ledger.SalesChange, request: Request):
        ca_only(request)
        check_ledger_item(body)
        with lock:
            prior = s["sales"].get(sid)
            if not prior or prior.get("void"):
                raise HTTPException(404, "No such active sale.")
            if prior["version"] != body.version:
                raise HTTPException(409, "Sale changed; refresh before editing.")
            if any(r["id"] != sid and r["invoice_no"].casefold() == body.invoice_no.casefold()
                   and r["doc_type"] == body.doc_type.value and not r.get("void") for r in s["sales"].values()):
                raise HTTPException(409, "That sales document is already recorded.")
            r = ledger.row(body, id=sid, version=prior["version"] + 1, source="manual")
            s["sales"][sid] = r
            ledger_log("sale corrected", r, request)
            save()
            return r

    @app.post("/api/ledger/sales/{sid}/void")
    def void_sale(sid: str, body: ledger.Remove, request: Request):
        ca_only(request)
        with lock:
            prior = s["sales"].get(sid)
            if not prior or prior.get("void"):
                raise HTTPException(404, "No such active sale.")
            if prior["version"] != body.version:
                raise HTTPException(409, "Sale changed; refresh before voiding.")
            r = {**prior, "void": True, "version": prior["version"] + 1}
            s["sales"][sid] = r
            ledger_log("sale voided", r, request)
            save()
            return r

    @app.post("/api/ledger/purchases")
    def create_purchase(body: ledger.Entry, request: Request):
        ca_only(request)
        check_ledger_item(body, purchase=True)
        if body.doc_type.value != "INV":
            raise HTTPException(422, "Manual intake supports purchase invoices only. Use the register for credit/debit notes.")
        g = gstin.check(body.gstin)
        split = RULES.evaluate("gst.tax_split", body.invoice_date, supplier_state=g.state_code,
                               place_of_supply=shop.profile.state_code, igst=body.igst, cgst=body.cgst, sgst=body.sgst)
        if not split.value["ok"]:
            raise HTTPException(422, split.explanation)
        with lock:
            books, records, _, _ = snapshot()
            if any(gstin.check(b.supplier_gstin_raw).gstin == body.gstin and norm_inv(b.invoice_no) == norm_inv(body.invoice_no)
                   and b.doc_type == body.doc_type for b in books):
                raise HTTPException(409, "Purchase already present; correct it through the source register.")
            b = BookEntry(id="M-" + secrets.token_hex(8), supplier_gstin_raw=body.gstin, supplier_name=body.party,
                          invoice_no=body.invoice_no, invoice_date=body.invoice_date, doc_type=body.doc_type,
                          taxable_value=body.taxable, rate=body.rate, igst=body.igst, cgst=body.cgst, sgst=body.sgst,
                          source="manual")
            matches = [m for m in reconcile(books + [b], records, RULES, agent_cases.period_start(shop.period))
                       if m.book_id == b.id]
            # Do not let a manual ledger entry clear an existing W1 decision.
            s["seen"].append(b)
            for c in agent_cases.from_matches(matches, [b], records, shop.period, lang, shop, skipped=s["skipped"]):
                s["cases"][c["case_id"]] = c
                s["agent"].open(c)
            r = ledger.purchase(b, match=matches[0].status.value if matches else None)
            ledger_log("purchase entered", r, request)
            save()
            if saved:
                known_f.write_text(json.dumps(s["cases"]))
            return r

    @app.post("/api/ledger/purchases/{bid}/void")
    def void_manual_purchase(bid: str, request: Request):
        ca_only(request)
        with lock:
            b = next((b for b in s["seen"] if b.id == bid and b.id.startswith("M-")), None)
            if b is None:
                raise HTTPException(404, "Only manual purchases can be voided here.")
            _, _, matches, _ = snapshot()
            ms = [m for m in matches if m.book_id == bid]
            case_id = f"W2:{bid}"
            v = view(case_id) if case_id in s["cases"] else None
            if any(m.portal_key for m in ms) or (v and ((v["waiting"] or {}).get("type") != "approval" or v["outbox"])):
                raise HTTPException(409, "This purchase has a linked portal record or progressed case. Review with the CA; do not delete the evidence.")
            s["seen"].remove(b)
            s["skipped"] = [x for x in s["skipped"] if x["bill_id"] != bid]
            if v:
                s["cases"][case_id]["settled"] = "Manual purchase voided by the CA before sending a question."
                s["notes"].setdefault(case_id, []).append(stamp("ledger.purchase_voided", who(request), demo_day))
            ledger_log("manual purchase voided", ledger.purchase(b), request)
            save()
            if saved:
                known_f.write_text(json.dumps(s["cases"]))
            return {"ok": True}

    def recon_rows() -> list[dict]:
        books, records, matches, _ = snapshot()
        return reconcile_api.rows(books, records, matches, s["cases"])

    @app.get("/api/rules")
    def get_rules():
        return {"rules": rules_api.listing(today_here())}

    @app.post("/api/rules/{rule_id}")
    def run_rule(rule_id: str, body: RuleInputs):
        return rules_api.evaluate(rule_id, body.on or today_here(), body.inputs)

    def bill_outcome(bill_id: str, m, skipped: dict) -> tuple[str, str | None]:
        """What came of a photo bill, and the case that holds it (call under the lock)."""
        if f"W2:{bill_id}" in s["cases"]:
            return "Case open: the supplier hasn't reported it", f"W2:{bill_id}"
        if m and m.status == MatchStatus.MATCHED and f"W1:{m.portal_key}" in s["cases"]:
            return "The missing bill for this case", f"W1:{m.portal_key}"
        if m and m.status == MatchStatus.MATCHED:
            return "Matches GSTR-2B", None
        return (f"Not chased yet: {skipped[bill_id]}" if bill_id in skipped else m.reason if m else "Read"), None

    @app.get("/api/bills/{photo_id}")
    def review_bill(photo_id: str):
        """One bill photo for review: each field as read (unclear ones blank), the GSTIN check, the checks that
        failed, and how the bill matched GSTR-2B, with its case."""
        with lock:
            r = s["reads"].get(photo_id)
            if r is None:
                raise HTTPException(404, "No such bill photo.")
            _, records, matches, _ = snapshot()
            m = next((x for x in matches if x.book_id == photo_id), None)
            bill = next((b for b in s["seen"] if b.id == photo_id), None)
            outcome, case = bill_outcome(photo_id, m, {x["bill_id"]: x["why"] for x in s["skipped"]}) if bill \
                else (next((f"Needs a clearer photo: {u['issue']}" for u in s["unread"] if u.get("id") == photo_id), "Read"), None)
        raw = (r["read"].get("supplier_gstin") or {}).get("value")
        g = gstin.check(raw) if raw else None
        portal = next((p for p in records if m and f"{p.ctin}|{p.inum}" == m.portal_key), None)
        kept = photo_id in s["photos"] or (saved and (photos_d / photo_id).is_file())
        return {"photo_id": photo_id, "at": r["at"], "media_type": r["media_type"], "read": bill is not None, "photo": kept,
                "fields": [{"key": k, "value": (f := r["read"].get(k) or {}).get("value"),
                            "unclear": f.get("value") is None or f.get("confidence", 0) < MIN_CONFIDENCE}
                           for k in extract.FIELDS if r["read"].get(k) is not None],  # older reads lack newer fields
                "gstin": g and {"gstin": g.gstin, "valid": g.valid, "repaired": g.repaired, "reason": g.reason,
                                "state_code": g.state_code},
                "checks": r.get("rows", []), "checklist": r.get("checklist", []), "einvoice": r.get("einvoice"),
                "outcome": outcome, "case_id": case,
                "match": m and {"status": m.status.value, "reason": m.reason, "itc_at_risk": str(m.itc_at_risk)},
                "gstr2b": portal and {"supplier": portal.trdnm, "invoice_no": portal.inum, "date": portal.dt.isoformat(),
                                      "taxable": str(portal.txval), "tax": str(portal.igst + portal.cgst + portal.sgst)}}

    @app.get("/api/bills/{photo_id}/photo")
    def bill_photo(photo_id: str):
        """The bill photo as sent, for the review screen."""
        with lock:
            r = s["reads"].get(photo_id)  # only a known id ever names a file
            image = s["photos"].get(photo_id)
        if r is not None and saved and (photos_d / photo_id).is_file():
            image = (photos_d / photo_id).read_bytes()
        if r is None or image is None:
            raise HTTPException(404, "No such bill photo.")
        return Response(image, media_type=r["media_type"])

    @app.get("/api/bills")
    def list_bills():
        """Every bill photo read so far, newest first, with what came of it. The demo also lists its sample photos."""
        with lock:
            _, _, matches, _ = snapshot()
            by_bill = {m.book_id: m for m in matches if m.book_id}
            skipped = {x["bill_id"]: x["why"] for x in s["skipped"]}
            out = []
            for b in reversed(s["seen"]):
                outcome, case = bill_outcome(b.id, by_bill.get(b.id), skipped)
                out.append({"bill_id": b.id, "supplier": b.supplier_name, "invoice_no": b.invoice_no,
                            "date": b.invoice_date.isoformat(), "tax": str(b.tax), "outcome": outcome, "case_id": case,
                            "photo_id": b.id if b.id in s["reads"] else None,
                            "filename": s["reads"].get(b.id, {}).get("filename")})
            out[:0] = [{"bill_id": None, "supplier": None, "invoice_no": None, "date": u["at"], "tax": None,
                        "outcome": f"Needs a clearer photo: {u['issue']}", "case_id": None, "photo_id": u.get("id"),
                        "filename": u.get("filename")}
                       for u in reversed(s["unread"])]
        # only the samples made out to this client: another shop's bill would only fail "made out to this shop"
        samples = [{"name": p.stem, "label": p.stem.split("_", 1)[0].title() + ": " +
                    p.stem.split("_", 1)[1].replace("_", " ").replace("2b", "GSTR-2B")}
                   for p in sorted(SAMPLE_BILLS.glob("*.png"))
                   if sample_buyer(p) == shop.profile.gstin] if mode == "demo" else []
        return {"bills": out, "samples": samples}

    @app.get("/api/bills/samples/{name}")
    def sample_bill(name: str):
        """A sample bill photo (fictional), so a visitor can try the bill inbox without one of their own."""
        f = SAMPLE_BILLS / f"{name}.png"
        if mode != "demo" or f.parent != SAMPLE_BILLS or not f.is_file():
            raise HTTPException(404, "No such sample bill.")
        return Response(f.read_bytes(), media_type="image/png")

    @app.get("/api/reconcile")
    def get_reconcile():
        with lock:
            rows = recon_rows()
            return {"period": shop.period, "rows": rows, "summary": reconcile_api.summary(rows),
                    "itc": credit.jsonable(reconcile_api.itc_table(money()))}

    @app.get("/api/money")
    def get_money():
        """Every money total and the bills behind it (see `credit`): one name and one figure for each."""
        with lock:
            m = money()
            return {**credit.jsonable(m), "cash_line": cash_line(m["held"]["gst"])}

    @app.get("/api/gstr3b")
    def get_gstr3b():
        """A GSTR-3B draft: Table 4 from the Return pack figures; every other table says what data it needs."""
        with lock:
            return credit.jsonable(gstr3b.draft(money(), shop.period))

    @app.post("/api/rcm/rent")
    def rcm_rent(body: RcmRent):
        """Rent paid to an unregistered landlord: the tax the shop pays in cash (reverse charge) and a self-invoice draft."""
        p = shop.profile
        inputs = body.model_dump(exclude={"landlord", "address"})
        inputs["shop_scheme"] = p.scheme.value
        result = rules_api.evaluate("gst.rcm_rent", body.received_on, inputs)
        v = result["value"]
        invoice = None
        if v["applies"]:
            invoice = {"title": "Self-invoice for rent (reverse charge)", "law": "Section 31(3)(f) of the CGST Act and Rule 47A",
                       "issue_by": v["self_invoice_by"], "number": "Next number in the shop's self-invoice series",
                       "buyer": {"name": p.trade_name or p.legal_name, "legal_name": p.legal_name, "gstin": p.gstin,
                                 "state_code": p.state_code},
                       "supplier": {"name": body.landlord or "Landlord's name", "address": body.address or "Landlord's address",
                                    "gstin": "Not registered"},
                       "sac": v["sac"], "description": "Renting of non-residential property (shop)", "taxable": v["taxable"],
                       "rate": v["rate"], "supplier_state": body.supplier_state, "property_state": body.property_state,
                       "received_on": body.received_on, "cgst": v["cgst"], "sgst": v["sgst"], "igst": v["igst"], "tax": v["tax"],
                       "reverse_charge": "Yes",
                       "note": "Draft only. Verify the tax point, location and eligibility before use. Vouchsafe files and pays nothing."}
        return {"result": result, "self_invoice": invoice}

    def bill_hsn(bill_id: str) -> str:
        """The HSN codes read off the bill's photo, if it has one (call under the lock)."""
        return ((s["reads"].get(bill_id, {}).get("read") or {}).get("hsn") or {}).get("value") or ""

    @app.get("/api/eway/bills")
    def eway_bills():
        """Purchase bills an e-way bill can be drafted from, largest first, with whether one was needed."""
        with lock:
            books = snapshot()[0]
            out = []
            for b in sorted(books, key=lambda b: b.taxable_value + b.tax, reverse=True):
                value = b.taxable_value + b.tax
                needed = RULES.evaluate("ewb.threshold", b.invoice_date, value=value,
                                        inter_state=b.supplier_gstin_raw.strip()[:2] != shop.profile.state_code).value["needed"]
                out.append({"bill_id": b.id, "supplier": b.supplier_name, "invoice_no": b.invoice_no,
                            "date": b.invoice_date.isoformat(), "value": str(value), "needed": needed, "hsn": bill_hsn(b.id)})
            return {"bills": out, "today": today_here().isoformat()}

    @app.post("/api/eway/draft")
    def eway_draft(body: EwayDraft):
        """A draft e-way bill from one purchase bill: every field checked by a rule card; the number is SIMULATED."""
        with lock:
            bill = next((b for b in snapshot()[0] if b.id == body.bill_id), None)
            if bill is None:
                raise HTTPException(404, f"No bill {body.bill_id} in this client's books.")
            return credit.jsonable(ewaybill.draft(bill, shop.profile, RULES, hsn=body.hsn, vehicle_no=body.vehicle_no,
                                                  from_pin=body.from_pin, to_pin=body.to_pin,
                                                  distance_km=body.distance_km, generate_on=body.generate_on))

    @app.get("/api/impact")
    def get_impact():
        """What Vouchsafe did for this client's month, counted from the cases (the Impact page)."""
        with lock:
            books, _, _, vs = snapshot()
            views = [{**v, "facts": v["facts"] or s["cases"][cid]["facts"], "workflow": s["cases"][cid]["workflow"]}
                     for cid, v in vs.items()]
            return impact.build(shop.period, mode == "real", books, money(), views,
                                {cid: status(cid, v) for cid, v in vs.items()}, s["notes"])

    def ims_now() -> list:
        """The portal's GSTR-2B as it is now: a supplier's GSTR-1A adds records the downloaded file lacks."""
        r = portal.get("/mock-gstn/gstr2b", params={"gstin": shop.profile.gstin, "rtnprd": shop.period})
        r.raise_for_status()
        return data.portal_records_from_2b(r.json())

    def ims_state() -> dict:
        records = ims_now()
        r = portal.get("/mock-gstn/ims", params={"gstin": shop.profile.gstin, "rtnprd": shop.period})
        r.raise_for_status()
        rows = reconcile_api.ims_rows(r.json()["records"], records, s["ims_queue"])
        advice = {x["case_id"]: x["reason"] for x in recon_rows() if x.get("case_id")}
        for row in rows:  # what the CA needs beside the choice: the case, its latest reply and the matcher's advice
            if w4_open(row["key"]):  # a credit note is decided on its open case, bound to the text shown
                row.update({"case_id": f"W4:{row['key']}", "locked": True})
                continue
            cid = f"W1:{row['key']}"
            if cid in s["cases"]:
                said = [e for e in view(cid)["timeline"] if e["kind"] == "shop.replied"]
                row.update({"case_id": cid, "recommendation": advice.get(cid), "last_reply": said[-1]["summary"] if said else None})
        return {"_simulated": True, "rows": rows}

    @app.get("/api/ims")
    def get_ims():
        with lock:
            return ims_state()

    @app.post("/api/ims")
    def decide_ims(body: ImsDecision, request: Request):
        """The CA's choice, queued. Nothing reaches the (simulated) portal until Push."""
        ca_only(request)
        with lock:
            p = next((p for p in ims_now() if f"{p.ctin}|{p.inum}" == body.key), None)
            if not p:
                raise HTTPException(404, "That record is not in IMS for this period.")
            if w4_open(body.key):
                raise HTTPException(409, "Decide this credit note on its case, so the text you approve is the one saved.")
            if why := reconcile_api.check_decision(p, body.action, body.reason, agent_cases.period_start(shop.period)):
                raise HTTPException(422, why)
            s["ims_queue"][body.key] = {"action": body.action, "reason": body.reason.strip(), "state": "ready"}
            note(f"IMS:{body.key}", "ca.ims_queued", f"{body.action} staged for {p.trdnm} {p.inum}; not saved to the portal yet")
            return ims_state()

    @app.post("/api/ims/undo")
    def undo_ims(body: ImsUndo, request: Request):
        """Take back a staged choice before it is saved. A saved choice is on the (simulated) portal and stays."""
        ca_only(request)
        with lock:
            q = s["ims_queue"].get(body.key)
            if q is None:
                raise HTTPException(404, "No staged choice for that invoice.")
            if q["state"] == "pushed":
                raise HTTPException(409, "That choice is already saved to the portal. Change it with a new choice.")
            del s["ims_queue"][body.key]
            note(f"IMS:{body.key}", "ca.ims_undone", f"Staged {q['action']} taken back before it was saved")
            return ims_state()

    @app.post("/api/ims/push")
    def push_ims(request: Request):
        ca_only(request)
        with lock:
            for k, q in s["ims_queue"].items():
                if q["state"] == "pushed":
                    continue
                ctin, inum = k.split("|", 1)
                r = portal.post("/mock-gstn/ims/save", json={"gstin": shop.profile.gstin, "rtnprd": shop.period,
                                "actions": [{"ctin": ctin, "inum": inum, "action": q["action"]}]})
                q.update({"state": "pushed", "error": None} if r.is_success
                         else {"state": "failed", "error": f"The portal refused it ({r.status_code})."})
                if r.is_success:
                    note(f"IMS:{k}", "ca.ims_pushed", f"{q['action']} saved to the simulated portal")
            return ims_state()

    read_notice_page = notice_mod.call_model if real else notice_mod.replay_sample

    def notice_view(nid: str) -> dict:
        n = s["notices"].get(nid)
        if n is None:
            raise HTTPException(404, "No such notice.")
        got = notice_mod.check(notice_mod.NoticeRead.model_validate(n["read"]), shop.profile, today_here())
        return {"id": nid, "at": n["at"], "filename": n["filename"], **got, "ready": n.get("ready")}

    def notice_with_voice(nid: str, request: Request) -> dict:
        n = notice_view(nid)
        r = n["reply"]
        # Existing checked outputs, not model-written legal advice or a fresh deadline calculation.
        parts = [n["what"] or "The notice type needs verification.", r["explanation"], n["adds_up_text"]]
        if r.get("review"):
            parts.append("Verify the reply date and any extension before acting.")
        if n["gstin_ok"] is not True:
            parts.append("Check that this notice belongs to this business.")
        if n["unclear"]:
            parts.append("Some fields were not read clearly: " + ", ".join(n["unclear"]) + ".")
        if n["gather"]:
            parts.append("Documents to gather: " + "; ".join(n["gather"]) + ".")
        parts.append("For CA review. Nothing has been filed or paid.")
        text = "\n".join(parts)
        return {**n, "voice_text": text, "voice_id": issue_voice(text, "en-IN", request)}

    @app.get("/api/notices")
    def get_notices():
        with lock:
            rows = []
            for nid in s["notices"]:
                v = notice_view(nid)
                rows.append({"id": nid, "at": v["at"], "form": v["form"], "reference_no": v["reference_no"],
                             "reply_by": v["reply"].get("reply_by"), "days_left": v["reply"].get("days_left"),
                             "ready": v["ready"] is not None})
            samples = [{"name": p.stem, "label": "Sample DRC-01C (simulated)"}
                       for p in sorted(notice_mod.SAMPLES.glob("*.png"))] if mode == "demo" else []
            return {"notices": rows, "samples": samples}

    @app.get("/api/notices/samples/{name}")
    def sample_notice(name: str):
        f = notice_mod.SAMPLES / f"{name}.png"
        if mode != "demo" or f.parent != notice_mod.SAMPLES or not f.is_file():
            raise HTTPException(404, "No such sample notice.")
        return Response(f.read_bytes(), media_type="image/png")

    @app.post("/api/notices")
    async def add_notice(request: Request):
        """A notice, as a photo or a PDF: read the printed fields, check them, draft the covering reply."""
        media_type = request.headers.get("content-type", "").split(";")[0]
        if media_type not in extract.MEDIA_TYPES.values():
            raise HTTPException(415, "Send a PNG, JPEG or WebP photo, or a PDF.")
        image = await request.body()
        if not image or len(image) > MAX_PHOTO:
            raise HTTPException(413, "The notice is empty or over 10 MB.")
        filename = unquote(request.headers.get("x-filename", "")).replace("/", "_").replace("\\", "_")[:120] or None
        with lock:
            run_now = s["run"]
        try:  # the vision call takes seconds: outside the lock
            with meter.on_case(f"{client_id}:notices"):
                read = notice_mod.read_notice(image, media_type, call=read_notice_page)
        except llm.LLMError as e:
            raise HTTPException(502, f"Could not read the notice: {e}") from None
        with lock:
            same_run(run_now)
            nid = f"N{len(s['notices']) + 1:03d}"
            s["notices"][nid] = {"at": today_here().isoformat(), "filename": filename, "read": read.model_dump()}
            save()
            return notice_with_voice(nid, request)

    @app.get("/api/notices/{nid}")
    def get_notice(nid: str, request: Request):
        with lock:
            return notice_with_voice(nid, request)

    @app.post("/api/notices/{nid}/ready")
    def notice_ready(nid: str, body: Confirm, request: Request):
        """The CA marks the covering reply ready to file on the portal. Counts only for the exact draft shown."""
        ca_only(request)
        with lock:
            v = notice_view(nid)
            if body.sha256 != v["cover_sha256"]:
                raise HTTPException(409, "The draft changed since it was shown. Open it again.")
            s["notices"][nid]["ready"] = {"sha256": v["cover_sha256"], "by": who(request), "at": today_here().isoformat()}
            note(f"NOTICE:{nid}", "ca.notice_ready", f"Reply to {v['form']} {v['reference_no']} marked ready to file on the GST portal")
            return notice_with_voice(nid, request)

    @app.get("/api/suppliers")
    def get_suppliers():
        with lock:
            rows = recon_rows()
            names = {cid: c["facts"].get("supplier", "") for cid, c in s["cases"].items()}
            vs = suppliers_api.vendors(rows, names, s["cases"], {c: view(c) for c in s["cases"]}, today_here())
            return {"suppliers": vs, "totals": suppliers_api.totals(vs)}

    @app.post("/api/suppliers/check")
    def check_suppliers(request: Request):
        """Every supplier GSTIN in the books, photos and GSTR-2B: check digit, simulated registration status, last GSTR-1 date."""
        ca_only(request)
        with lock:
            records = data.portal_records_from_2b(shop.gstr2b())
            named = {p.ctin: p.trdnm for p in records}
            named.update({b.supplier_gstin_raw: b.supplier_name for b in shop.books() + s["seen"]})
            rows = suppliers_api.check_all(named, records, lambda g: portal.get(f"/mock-gstn/suppliers/{g}").json())
            note("SUPPLIERS", "ca.gstins_checked", f"Checked {len(rows)} supplier GSTINs against the simulated portal")
            return {"rows": rows, "simulated": True}

    def due_rows() -> list[dict]:
        p = shop.profile
        return deadlines_api.upcoming(shop.period, p.scheme.value, p.state_code, today_here())

    @app.get("/api/deadlines")
    def get_deadlines():
        with lock:
            seen = list(s["seen"])  # a snapshot: an upload may be adding to it
        return {"today": today_here().isoformat(), "client": shop.profile.trade_name or shop.profile.legal_name,
                "rows": due_rows(), "closing": deadlines_api.closing(shop.profile.scheme.value, shop.profile.state_code, today_here()),
                "msme": deadlines_api.msme(shop.books() + seen, shop.suppliers(), today_here())}

    def tally_export():
        with lock:
            return tally.purchase_xml(snapshot()[0], shop.profile, shop.period)

    @app.get("/api/tally")
    def get_tally_summary():
        return tally_export()[1]

    @app.get("/api/tally.xml")
    def get_tally_xml():
        xml, _ = tally_export()
        return Response(xml, media_type="application/xml",
                        headers={"Content-Disposition": f'attachment; filename="vouchsafe-{shop.period}-purchases.xml"'})

    @app.get("/api/deadlines.ics")
    def get_ics():
        text = deadlines_api.ics(due_rows(), shop.profile.trade_name or shop.profile.legal_name)
        return Response(text, media_type="text/calendar",
                        headers={"Content-Disposition": 'attachment; filename="gst-deadlines.ics"'})

    @app.get("/api/audit")
    def get_audit():
        with lock:
            return audit_api.chain({**{k: v for k, v in s["notes"].items() if k not in s["cases"]},  # OWNER, IMS:..., NOTICE:...
                                    **{c: view(c)["timeline"] + s["notes"].get(c, []) for c in s["cases"]}})

    @app.post("/api/audit/verify")
    def verify_audit(body: AuditCopy):
        return audit_api.verify(body.events, body.fingerprint)

    def all_messages() -> list[dict]:
        """Every message sent and reply heard, newest first (call under the lock)."""
        people = {cid: (c["facts"].get("to") or c["facts"].get("supplier") or "",  # who was asked: their replies
                        c["facts"].get("lang") or lang) for cid, c in s["cases"].items()}
        views = {c: (v := view(c)) | {"timeline": v["timeline"] + s["notes"].get(c, []),
                                       "voice_replies": s["voice"].get(c, [])} for c in s["cases"]}
        return conversations_api.messages(views, people)

    @app.get("/api/conversations")
    def get_conversations():
        with lock:
            return {"messages": all_messages(), "inbox": list(reversed(s["inbox"])),
                    "run": s["run"], "waiting": [cid for cid in s["cases"] if (view(cid)["waiting"] or {}).get("type") == "reply"],
                    "can_reply": mode == "demo" or phone_send is not None, "demo": mode == "demo"}

    @app.post("/api/conversations/demo-message")
    def demo_message(body: ChatDraft, request: Request):
        demo_only()
        ca_only(request)
        if body.person != "receiver":
            raise HTTPException(422, "Rehearsal uses the fictional shop receiver only.")
        phone_inbox("receiver", "Fictional shop receiver", {"id": secrets.token_hex(8), "from": "demo",
                     "type": "text", "text": body.text, "simulated": True})
        return {"ok": True}

    @app.post("/api/conversations/draft")
    def chat_draft(body: ChatDraft, request: Request):
        ca_only(request)
        text = body.text.strip()
        if not text:
            raise HTTPException(422, "Write a reply first.")
        with lock:
            recent = next((r for r in reversed(s["inbox"]) if r["person"] == body.person), None)
            if not recent:
                raise HTTPException(404, "No such linked conversation.")
            if mode != "demo" and phone_send is None:
                raise HTTPException(409, "Telegram is not enabled.")
            token = secrets.token_urlsafe(24)
            while len(s["chat_drafts"]) >= 32:
                s["chat_drafts"].pop(next(iter(s["chat_drafts"])))
            draft = {"token": token, "person": body.person, "label": recent["label"], "text": text,
                     "user": who(request)}
            s["chat_drafts"][token] = draft
            return {k: v for k, v in draft.items() if k != "user"}

    @app.post("/api/conversations/send")
    def chat_send(body: ChatConfirm, request: Request):
        ca_only(request)
        with lock:
            draft = s["chat_drafts"].get(body.token)
            if not draft or draft["user"] != who(request):
                raise HTTPException(409, "Draft expired. Preview it again.")
            del s["chat_drafts"][body.token]
            run_now = s["run"]
        try:
            how = phone_send(draft["person"], draft["text"]) if phone_send else "simulated channel"
        except live.ERRORS:
            raise HTTPException(502, "Message could not be confirmed sent. Check the phone before retrying.") from None
        with lock:
            same_run(run_now)
            msg = {k: draft[k] for k in ("person", "label", "text")}
            msg.update(id=secrets.token_hex(16), direction="sent", source=how,
                       at=datetime.now().astimezone().isoformat(), approved_by=who(request))
            s["inbox"].append(msg)
            save()
            return msg

    @app.get("/api/settings")
    def get_settings(request: Request):
        """This client's settings page: business details from its profile, the people asked and their languages,
        and which AI service reads bills and replies (real client data needs a paid key)."""
        p = shop.profile
        try:
            provider = llm.provider()
        except llm.LLMError:
            provider = None
        with lock:
            people = sorted({(c["facts"]["to"], c["facts"].get("lang") or lang)
                             for c in s["cases"].values() if c["facts"].get("to")})
        return {"business": {"trade_name": p.trade_name, "legal_name": p.legal_name, "gstin": p.gstin,
                             "state_code": p.state_code, "scheme": p.scheme.value, "holder_type": p.holder_type,
                             "turnover": str(p.prior_year_turnover), "period": shop.period,
                             "language": language.LANGUAGES.get(app_lang, app_lang)},  # the language messages go out in
                "people": [{"who": who, "language": language.LANGUAGES.get(code, code)} for who, code in people],
                "ai": {"live": real or lv is not None, "provider": provider, "model": os.environ.get("LLM_MODEL") or None,
                       "paid": os.environ.get("PAID_LLM") == "yes"},
                "role": request.headers.get(ROLE_HEADER)}  # who is looking: ca, assistant or owner (none in the demo)

    @app.get("/api/suppliers/{name}")
    def get_supplier(name: str):
        """One supplier's page: bills, GSTR-2B presence, open cases with the GST at stake, every message."""
        with lock:
            by_gstin = {p.ctin: p.trdnm for p in data.portal_records_from_2b(shop.gstr2b())}
            by_gstin.update({gstin.check(b.supplier_gstin_raw).gstin: b.supplier_name for b in shop.books() + s["seen"]})
            names = {cid: c["facts"].get("supplier") or by_gstin.get(c["facts"].get("ctin"), "")  # W3 has only the GSTIN
                     for cid, c in s["cases"].items()}
            cases = {}
            for cid, c in s["cases"].items():
                v = view(cid)
                st = status(cid, v)
                cases[cid] = {"workflow": c["workflow"], "status": st,
                              "stake": stake(c["workflow"], v["facts"] or c["facts"])}
            got = suppliers_api.page(name, recon_rows(), names, cases, all_messages(), today_here())
            if got is not None:
                mine = [g for g, n in by_gstin.items() if n == name]
                recs = [p for p in data.portal_records_from_2b(shop.gstr2b()) if p.ctin in mine]
                st = portal.get(f"/mock-gstn/suppliers/{mine[0]}").json() if mine else None
                got["filing"] = suppliers_api.filing(recs, st) if mine else None
        if got is None:
            raise HTTPException(404, "No bills or cases for that supplier.")
        return got

    app.get("/api/proof")(proof)

    @app.get("/api/evidence")
    def evidence_page():
        return {"matching": evidence.matching(shop), **proof()}

    @app.get("/api/costs")
    def costs():
        """What the AI and voice cost for this client's cases (measured), and the JanAI Café helper's visits."""
        prefix = f"{client_id}:"
        with lock:
            ids = [prefix + c for c in s["cases"]] + [prefix + "bill photos", prefix + "read-back"]
            timelines = {cid: view(cid)["timeline"] for cid in s["cases"]}
        m = meter.summary(ids)
        m["cases"] = {k.removeprefix(prefix): v for k, v in m["cases"].items()}
        visits = answered = 0
        for tl in timelines.values():
            asked = False
            for e in tl:
                if e["kind"] == "cafe.requested":
                    visits, asked = visits + 1, True
                elif e["kind"] == "shop.replied" and asked:
                    answered, asked = answered + 1, False
        fee = meter._price("CAFE_FEE_PER_VISIT_INR")
        return {"meter": m, "cafe": {"visits": visits, "answered": answered,
                                     "fee_per_visit": str(fee) if fee is not None else None,
                                     "earned": str(fee * answered) if fee is not None else None}}

    @app.get("/api/ims-list")
    def ims_list():
        """IMS actions to apply on the real GST portal, from the cases (the portal here is simulated): each invoice
        kept Pending or decided by the CA, with the last return that can still claim it."""
        rows = []
        with lock:
            for cid, c in s["cases"].items():
                v = view(cid)
                f = v["facts"] or c["facts"]
                for e in v["timeline"]:
                    if e["kind"] not in ("ims.pending_saved", "ims.ca_saved"):
                        continue
                    action = e["summary"].split()[1].rstrip(",").title()  # "CP/7781 PENDING" -> Pending
                    last = next((d for d in deadlines(f, shop.today, shop.profile) if d["rule"] == "itc.time_limit_16_4"),
                                None)
                    rows.append({"case_id": cid, "supplier": f.get("supplier"), "gstin": f.get("ctin"),
                                 "invoice_no": f.get("invoice_no"), "invoice_date": f.get("invoice_date"),
                                 "value": rupees(Decimal(v)) if (v := f.get("value") or f.get("filed_value")) else None,
                                 "action": action,
                                 "decided_at": e["at"], "claim_by": last and last["date"],
                                 "days_left": last and last["days_left"]})
        return {"rows": sorted(rows, key=lambda r: (r["action"] != "Pending", r["days_left"] or 0)),
                "note": "Apply these on the GST portal's IMS page. Vouchsafe never acts on the real portal."}

    @app.post("/api/reset")
    def reset_route():
        demo_only()
        with lock:
            reset()
            return {"cases": len(s["cases"])}

    if DIST.is_dir():
        app.mount("/", PageFiles(directory=DIST, html=True), name="page")
    return app


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", choices=sorted(language.LANGUAGES), default="ta-IN", help="the shop's language")
    ap.add_argument("--channel", choices=["none", "telegram"], default="none")
    ap.add_argument("--live", action="store_true", help="the LLM translates and reads replies (key in .env)")
    ap.add_argument("--live-ai", action="store_true",
                    help="the fictional demo with live AI for Ask, replies and translations (free key; or LIVE_AI=1)")
    ap.add_argument("--port", type=int, help="default: 8000, or 8001 for local --real")
    ap.add_argument("--host", default="127.0.0.1",
                    help="0.0.0.0 to serve publicly: the offline sample demo, or the product (--real) invite-only")
    ap.add_argument("--real", action="store_true", help="the product: CAs sign in and see only their own clients")
    ap.add_argument("--demo-uploads", action="store_true", help="local demo: add fictional clients and files alongside all samples")
    ap.add_argument("--var", default="var", help="with --real: folder for accounts and saved cases")
    ap.add_argument("--only", nargs="*", metavar="SLUG",
                    help="the demo with only these sample clients (none if empty); the visitor adds their own client too")
    a = ap.parse_args(argv)
    if a.channel == "telegram":  # fail now, not on the first click; the product messages linked chats, not a demo chat
        for name in ("TELEGRAM_BOT_TOKEN",) if a.real else live.SETTINGS["telegram"]:
            telegram.setting(name)
    llm.load_dotenv()
    public = a.host != "127.0.0.1"
    if a.demo_uploads and (public or a.real):
        ap.error("--demo-uploads is only for the local sample demo")
    a.live_ai = (a.live_ai or os.environ.get("LIVE_AI") == "1") and live_ai_mod.has_key() and not (a.real or a.live)  # the product uses --live and a paid key
    if a.live_ai and data.SCENARIO["real"]:
        ap.error("live AI on the free tier is for the fictional demo only: real cases need --live with a paid key")
    if public and not a.real and (a.live or a.channel != "none" or data.SCENARIO["real"] or a.only is not None):
        ap.error("a public host serves the offline sample demo only: no keys, no real messages, no real data "
                 "(the product is --real)")
    if public and a.real:  # the product on a server: invited CAs only, and real bills only through a paid AI key
        if not os.environ.get("SIGNUP_CODES", "").strip():
            ap.error("the product on a public host is invite-only: set SIGNUP_CODES in .env")
        if (a.live or a.channel != "none") and os.environ.get("PAID_LLM") != "yes":
            ap.error("real clients go only through a paid AI key (free tiers may train on the data): "
                     "set PAID_LLM=yes in .env once LLM_PROVIDER uses a paid key")
    if data.SCENARIO["real"] and (a.live or a.channel != "none") and os.environ.get("PAID_LLM") != "yes":
        ap.error("real cases go only through a paid AI key (free tiers may train on the data): "
                 "set PAID_LLM=yes in .env once LLM_PROVIDER uses a paid key")
    if a.real:
        from gstagent.workspaces import make_real_app
        app = make_real_app(Path(a.var), functools.partial(make_app, live_llm=a.live, live_ai=a.live_ai), channel=a.channel,
                            ai=a.live or a.channel != "none", paid=os.environ.get("PAID_LLM") == "yes")
    elif (data.DEFAULT_DIR / "practice.json").exists():  # the demo: a sample CA practice, one copy per visitor
        practice = json.loads((data.DEFAULT_DIR / "practice.json").read_text())
        if unknown := set(a.only or ()) - {s["slug"] for s in practice}:
            ap.error(f"no such sample client: {', '.join(sorted(unknown))}")
        import tempfile

        from gstagent.workspaces import make_real_app
        app = make_real_app(Path(tempfile.mkdtemp(prefix="vouchsafe-demo-")), functools.partial(make_app, live_llm=a.live, live_ai=a.live_ai),
                            channel=a.channel, practice=[s for s in practice if a.only is None or s["slug"] in a.only],
                            sample_lang=a.lang, warm=True, own=a.demo_uploads or a.only is not None)
    else:  # a folder of real cases (docs/real-cases.md): one shop
        app = make_app(a.lang, a.channel, a.live, live_ai=a.live_ai)
    # behind the HTTPS proxy (deploy/compose.yml): trust its X-Forwarded-Proto so sign-in cookies are marked Secure
    port = a.port if a.port is not None else (8001 if a.real and not public else 8000)
    uvicorn.run(app, host=a.host, port=port, log_level="warning", proxy_headers=True,
                forwarded_allow_ips=os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
