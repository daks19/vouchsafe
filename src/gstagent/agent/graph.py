"""The agent loop: one LangGraph thread per case.

Each case runs plan -> act -> wait -> re-check -> close or hand off to the CA. The graph pauses with
interrupt() before every outbound message, IMS action and CA hand-off, and while it waits for a reply
or a portal event. The SQLite checkpointer keeps every case across days and restarts.

Rules and Python decide every step. Claude only reads the receiver's reply (reply.py). Every drafted
text passes the number guard, and an approval counts only if it carries the hash of the exact text shown.
"""

from __future__ import annotations

import hashlib
import json
import operator
import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Callable, TypedDict

import httpx
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from gstagent import data, guard, gstin, language, meter, snapshots
from gstagent.agent import reply as reply_mod
from gstagent.agent.cases import CAFE_HELPER, period_start
from gstagent.llm import LLMError
from gstagent.matcher import AMOUNT_TOLERANCE, norm_inv, reconcile
from gstagent.models import BookEntry, MatchStatus, TaxpayerProfile
from gstagent.rules import RuleBook
from gstagent.rules.logic import rupees

RULES = RuleBook.load()
PROFILE = data.load_profile()
FORMS = ("GSTR-2B", "GSTR-1A", "GSTR-1", "GSTR-3B", "IFF")  # form names whose digits the guard may see
W4_REASONS = ("returned", "discount", "not_known")  # what the owner can say a credit note was for; else unclear
W4_OPTIONS = ("accept_full", "accept_part", "accept_none")  # the CA's three ways to accept a credit note in IMS
HEADS = ("igst", "cgst", "sgst")
MAX_ASKS = 2     # W1: ask the receiver at most twice, then hand to the CA
MAX_CHECKS = 3   # W2: re-check the portal three times, then hand to the CA
CA_IMS = {"accept": "ACCEPTED", "pending": "PENDING", "reject": "REJECTED",  # CA choice -> IMS action
          **{c: "ACCEPTED" for c in W4_OPTIONS}}
W1_HINT = {  # what the staff's answer means for the CA (never a decision)
    "partly_arrived": "Only part of the order came: the supplier should issue a credit note for the rest. ",
    "returned": "The goods went back: the supplier should issue a credit note. ",
    "other_branch": "It may belong to another branch or business: check the GSTIN before any IMS action. ",
}
CA_OUTCOME = {"accept": "The CA accepted it in IMS (SIMULATED).",
              "pending": "The CA kept it Pending in IMS (SIMULATED).",
              "reject": "The CA rejected it in IMS (SIMULATED).",
              "collect_proof": "The CA asked for the missing proof."}



def w1_label(answer: str) -> str:
    """A W1 reply read with a credit-note answer (discount, not known) says nothing about a delivery: ask again."""
    return "unclear" if answer in W4_REASONS and answer != "returned" else answer


def gstr3b_due(scheme: str, state_code: str, period: str) -> date | None:
    """The GSTR-3B that covers `period` (MMYYYY): the month's own, or the quarter's for QRMP (gst.filing_calendar)."""
    mm, yyyy = int(period[:2]), int(period[2:])
    if scheme == "regular_qrmp":
        mm = -(-mm // 3) * 3  # the quarter's last month: its GSTR-3B covers the whole quarter
    return RULES.evaluate("gst.filing_calendar", date(yyyy, mm, 1), scheme=scheme, state_code=state_code,
                          period=f"{mm:02d}{yyyy}").value.get("gstr3b")


def next_period(period: str, scheme: str) -> str:
    """The tax period after `period`: the next month, or for QRMP the first month of the next quarter."""
    mm, yyyy = int(period[:2]), int(period[2:])
    mm = (-(-mm // 3) * 3 if scheme == "regular_qrmp" else mm) + 1
    return f"{(mm - 1) % 12 + 1:02d}{yyyy + (mm - 1) // 12}"


def w4_amounts(waiting: dict, ans: dict) -> dict[str, Decimal] | str:
    """The CA's typed reduction per tax head, checked: each a rupee amount from 0 to that head's GST on the note."""
    got = {}
    for h in HEADS:
        raw = str((ans.get("amounts") or {}).get(h, "0")).strip() or "0"
        try:
            v = Decimal(raw)
        except ArithmeticError:
            return f"{h.upper()}: {raw!r} is not an amount"
        if not v.is_finite() or v.as_tuple().exponent < -2:
            return f"{h.upper()}: use rupees and paise, at most 2 decimals"
        if v < 0 or v > Decimal(waiting["heads"][h]):
            return f"{h.upper()}: between ₹0 and the note's {rupees(Decimal(waiting['heads'][h]))}"
        got[h] = v
    return got


class CaseState(TypedDict, total=False):
    case_id: str
    workflow: str                 # W1 | W2 | W3 | W4
    facts: dict                   # plain strings only; also the number guard's allow-list
    bill: dict                    # W2: the bill being chased (BookEntry as JSON)
    group: list[dict]             # W2: every bill of this supplier, when there are two or more
    sent_with: str                # the shared message already went out with this invoice's approval
    draft: dict                   # the action waiting for approval
    approved: bool
    by_hand: bool                 # the person sends the approved text themselves (WhatsApp click-to-send)
    reply: str
    answer: str
    asks: int
    checks: int
    snapshots: list[dict]
    missing: list[str]            # W3: evidence documents not in the pack
    evidence: list[dict]          # W3: per document, how many exposed bills have it
    decision: dict | None         # the CA's choice after a hand-off
    outcome: str
    timeline: Annotated[list[dict], operator.add]   # append-only audit log
    outbox: Annotated[list[dict], operator.add]     # messages sent (channel is simulated until 7 Dec)


IST = timezone(timedelta(hours=5, minutes=30), "IST")


def ist_date(iso: str) -> str:
    """A stored (UTC) timestamp as the day it was in India: dd-mm-yyyy."""
    return datetime.fromisoformat(iso).astimezone(IST).strftime("%d-%m-%Y")


def stamp(kind: str, summary: str, day: date | None = None) -> dict:
    """A history line, stamped now. `day` is a demo's own date: the stamp moves to it, keeping the time of day."""
    at = datetime.now(timezone.utc)
    if day:
        at += timedelta(days=(day - at.astimezone(IST).date()).days)
    return {"at": at.isoformat(timespec="seconds"), "kind": kind, "summary": summary}


def _dd(iso: str) -> str:
    return "-".join(reversed(iso.split("-")))


def filed_diffs(f: dict) -> list[str]:
    """W2 amount mismatch: what the supplier filed differently from the bill, in words. Names only what differs."""
    diffs = []
    if abs(Decimal(f["filed_taxable"]) - Decimal(f["taxable"])) > AMOUNT_TOLERANCE:
        diffs.append(f"taxable value {rupees(Decimal(f['filed_taxable']))}, but the bill says "
                     f"{rupees(Decimal(f['taxable']))}")
    if f.get("filed_date", f["invoice_date"]) != f["invoice_date"]:
        diffs.append(f"the date as {_dd(f['filed_date'])}, but the bill says {_dd(f['invoice_date'])}")
    return diffs


def _sha(d: dict) -> str:
    shown = {k: d.get(k) for k in ("kind", "to", "text", "text_en", "lang")}
    return hashlib.sha256(json.dumps(shown, sort_keys=True).encode()).hexdigest()


def _allowed(s: CaseState, extra: tuple = (), gstin: str | None = None) -> list:
    return [*s["facts"].values(), *FORMS, gstin or PROFILE.gstin, *extra]


def _draft(s: CaseState, kind: str, to: str, text: str, then: str, after: str | None = None,
           outcome: str | None = None, extra: tuple = (), gstin: str | None = None) -> dict:
    g = guard.check(text, _allowed(s, extra, gstin))
    if not g.ok:
        raise ValueError(f"number guard blocked a {kind}: {g.unknown}")
    return {"kind": kind, "to": to, "text": text, "lang": "en-IN", "approver": "owner", "then": then,
            "after": after, "outcome": outcome}


def guard_demo(waiting: dict, facts: dict) -> dict | None:
    """Stage demo: what if the AI changed one amount in the text awaiting approval? Runs the real checks on a copy;
    the case itself is untouched. None when the text has no rupee amount."""
    t = waiting["text"]
    m = re.search(r"₹\s?(\d+(?:,\d+)*(?:\.\d+)?)", t)  # not the comma that may follow the amount
    if not m:
        return None
    fake = rupees(Decimal(m.group(1).replace(",", "")) + 5000)
    text = t[:m.start()] + fake + t[m.end():]
    g = guard.check(text, [*_allowed({"facts": facts}), t])  # every figure in the shown text already passed
    shown = {"kind": waiting["action"], "to": waiting["to"], "text": text, "text_en": waiting.get("text_en"),
             "lang": waiting["lang"]}
    return {"real": m.group(0), "fake": fake, "text": text, "blocked": not g.ok, "unknown": list(g.unknown),
            "approval_still_valid": _sha(shown) == waiting["sha256"]}


def ca_problem(waiting: dict, ans: dict) -> str | None:
    """Why a CA decision can't be taken as given, or None. Checked by Agent.decide and again inside the graph."""
    if ans.get("sha256") != waiting["sha256"]:
        return "the hand-off text changed since it was shown"
    if ans.get("choice") not in waiting["options"]:
        return f"{ans.get('choice')!r} is not an option here; options: {', '.join(waiting['options'])}"
    if ans["choice"] == "closed" and not str(ans.get("reason") or "").strip():
        return "Closed needs a reason"
    if not set(ans.get("not_applicable") or []) <= set(waiting["missing"]):
        return "only missing documents can be marked not applicable"
    if "heads" in waiting:  # a credit note (W4): every choice but the full reduction needs a reason
        if ans["choice"] != "accept_full" and not str(ans.get("reason") or "").strip():
            return "Give a reason for this choice"
        if ans["choice"] == "accept_part" and isinstance(why := w4_amounts(waiting, ans), str):
            return why
    return None


def build(portal: httpx.Client, classify: Callable[[str, str], str], today: date | None, checkpointer,
          translate: Callable[[str, str], str] = language.translate,
          deliver: Callable[[dict], str] | None = None, profile: TaxpayerProfile | None = None,
          books: Callable[[], list[BookEntry]] | None = None):
    prof = profile or PROFILE  # the client's own business; the sample shop by default
    books = books or data.load_books  # the client's own bills (register and photos); the sample's by default
    fixed = today  # the sample's demo date; None means each step uses the real date (a server runs for days)

    def now() -> date:
        return fixed or date.today()

    def _event(kind: str, summary: str) -> dict:  # shadows the module's: a demo's history is on its own date
        return stamp(kind, summary, fixed)

    def draft(*a, **k) -> dict:
        return _draft(*a, gstin=prof.gstin, **k)

    def message(s: CaseState, text: str, after: str, outcome: str | None = None, extra: tuple = ()) -> dict:
        """A message to a person, in their language. The English stays beside it for the owner to check."""
        f = s["facts"]
        d = draft(s, "message", f["to"], text, then="send", after=after, outcome=outcome, extra=extra)
        lang = f.get("lang", "en-IN")
        name = language.LANGUAGES.get(lang, lang)
        if lang == "en-IN":
            return d
        try:
            t = translate(text, lang)
        except LLMError as e:
            return {**d, "note": f"Shown in English: no {name} version yet ({e})."}
        if not (guard.check(t, _allowed(s, extra, prof.gstin)).ok and guard.same_figures(text, t)):  # none added,
            # changed or dropped
            return {**d, "note": f"Shown in English: the {name} version changed a number."}
        return {**d, "text": t, "text_en": text, "lang": lang}

    def gstr2b(period: str) -> dict:
        r = portal.get("/mock-gstn/gstr2b", params={"gstin": prof.gstin, "rtnprd": period})
        r.raise_for_status()
        return r.json()

    # --- shared ----------------------------------------------------------------------------------
    def open_case(s: CaseState):
        f = s["facts"]
        what = f"{f.get('supplier', f['ctin'])} {f.get('invoice_no', '')}".strip()
        return {"asks": 0, "checks": 0, "timeline": [_event("case.open", f"{s['workflow']} case opened: {what}")]}

    def approve(s: CaseState):
        d, h = s["draft"], _sha(s["draft"])
        ans = interrupt({"type": "approval", "approver": d["approver"], "action": d["kind"], "to": d["to"],
                         "text": d["text"], "text_en": d.get("text_en"), "lang": d["lang"], "note": d.get("note"),
                         "sha256": h})
        ok = bool(ans.get("approve")) and ans.get("sha256") == h
        why = "approved" if ok else ("declined" if not ans.get("approve") else "declined (text changed since shown)")
        by = f" by {ans['by']}" if ans.get("by") else ""  # who actually pressed it, and where
        return {"approved": ok, "by_hand": ok and bool(ans.get("by_hand")), "sent_with": ans.get("sent_with") or "",
                "timeline": [_event(f"{d['approver']}.{why.split()[0]}", f"{d['kind']} {why}{by}")]}

    def declined(s: CaseState):
        return {"outcome": "Owner declined; nothing was sent.", "timeline": [_event("case.closed", "declined")]}

    def send(s: CaseState):
        d = s["draft"]
        kind = {"W1": "shop.asked", "W4": "owner.messaged"}.get(s["workflow"], "supplier.messaged")
        lang = language.LANGUAGES.get(d["lang"], d["lang"])
        item = {"case_id": s["case_id"], "ctin": s["facts"].get("ctin"), "to": d["to"], "lang": d["lang"], "text": d["text"], "text_en": d.get("text_en"),
                "note": d.get("note"), "sha256": _sha(d), "voice": s["workflow"] in ("W1", "W4")}  # the shop gets a voice note
        if s.get("sent_with"):  # one message for several bills: it is sent, and counted, only once
            item["grouped"], how = True, f"in one message with {s['sent_with']}"
        else:
            how = ("sent by hand on WhatsApp by the person who approved it" if s.get("by_hand")
                   else deliver(item) if deliver else "simulated channel")
        return {"outbox": [item], "timeline": [_event(kind, f"Sent to {d['to']} in {lang} ({how})")]}

    def done(s: CaseState):
        return {"outcome": s["draft"]["outcome"], "timeline": [_event("case.closed", s["draft"]["outcome"])]}

    def handoff_draft(s: CaseState):
        f = s["facts"]
        if s["workflow"] == "W1":
            who, said, replies = f.get("receiver", f["to"]), {}, []  # every reply, credited to whoever gave it
            for e in s.get("timeline", []):
                if e["kind"] == "cafe.requested":
                    who = CAFE_HELPER
                elif e["kind"] == "shop.replied":
                    said.setdefault(who, []).append(f'"{e["summary"]}"')
                    replies.append(e["summary"])
            heard = "; ".join(f"{w} replied: {' then '.join(r)}" for w, r in said.items()) or f"{f['to']} replied: \"\""
            text = (f"{f['supplier']} invoice {f['invoice_no']} dated {_dd(f['invoice_date'])} for "
                    f"{rupees(Decimal(f['value']))} is in GSTR-2B with no bill. {heard} "
                    f"(read as: {s.get('answer', 'no answer').replace('_', ' ')}). One staff answer is not proof. "
                    f"{W1_HINT.get(s.get('answer'), '')}The CA decides whether to reject it in IMS.")
            return {"draft": draft(s, "ca_handoff", "CA", text, then="handoff", extra=tuple(replies))}
        if s["workflow"] == "W4":
            return {"draft": w4_handoff(s)}
        today = now()
        tl = RULES.evaluate("itc.time_limit_16_4", today, invoice_date=f["invoice_date"], check_date=today,
                            filing_scheme=prof.scheme.value, state_code=prof.state_code)
        problem = {"missing_in_2b": "not in GSTR-2B", "amount_mismatch": "filed amount differs from the bill"}
        text = (f"{f['supplier']} has not fixed invoice {f['invoice_no']} ({problem[f['problem']]}) after "
                f"{s['checks']} portal checks. ITC at risk: {rupees(Decimal(f['at_risk']))}. {tl.explanation}")
        return {"draft": draft(s, "ca_handoff", "CA", text, then="handoff", extra=(str(s["checks"]), tl.explanation))}

    def handoff(s: CaseState):
        return {"timeline": [_event("ca.handoff", s["draft"]["text"])]}

    # --- the CA decides ----------------------------------------------------------------------------
    def ca_options(s: CaseState) -> tuple[list[str], dict | None]:
        """IMS choices only when the supplier's record is in IMS, and only those the rule card allows for it."""
        f = s["facts"]
        if s["workflow"] == "W3":
            return ["collect_proof", "closed"], None
        r = portal.get("/mock-gstn/ims", params={"gstin": prof.gstin, "rtnprd": f["period"]})
        r.raise_for_status()
        rec = next((x for x in r.json()["records"]
                    if x["ctin"] == f["ctin"] and norm_inv(x["inum"]) == norm_inv(f["invoice_no"])), None)
        cafe = ["cafe_visit"] if s["workflow"] == "W1" and not f.get("assisted") else []  # once per case
        if rec is None:
            return ["wait_supplier", "follow_up", *cafe, "closed"], None
        on = period_start(f["period"])
        choices = [c for c in CA_IMS if c != ("accept" if s["workflow"] == "W4" else None)  # W4: 3 kinds of Accept
                   and (s["workflow"] == "W4" or c not in W4_OPTIONS)]
        opts = [c for c in choices
                if RULES.evaluate("ims.treatment", on, doc_type=rec["doc_type"], action=CA_IMS[c]).value["allowed"]]
        close = [] if s["workflow"] == "W4" else ["closed"]  # a credit note ends in IMS: closing would leave it hanging
        return opts + cafe + close, {"key": rec["key"], "doc_type": rec["doc_type"], "action": rec["action"]}

    def ca_decide(s: CaseState):
        opts, rec = ca_options(s)
        w = {"type": "ca_decision", "text": s["draft"]["text"], "options": opts, "record": rec,
             "missing": s.get("missing", []), "sha256": _sha(s["draft"])}
        if s["workflow"] == "W4":  # the note's GST per head: the most the CA can reduce by
            w["heads"], w["tax"] = {h: s["facts"][h] for h in HEADS}, s["facts"]["tax"]
        ans = interrupt(w) or {}
        why = ca_problem(w, ans)
        if why:
            return {"decision": None, "timeline": [_event("ca.decision_refused", why)]}
        c, note, na = ans["choice"], str(ans.get("note") or "").strip(), list(ans.get("not_applicable") or [])
        summary = c + (f": {note}" if note else "") + (f"; reason: {ans['reason'].strip()}" if c == "closed" else "") \
            + (f"; not applicable: {', '.join(na)}" if na else "") + (f" (by {ans['by']})" if ans.get("by") else "")
        again = c in ("wait_supplier", "follow_up")  # another full round of portal checks
        return {"decision": {**ans, "record": rec}, "checks": 0 if again else s.get("checks", 0),
                "timeline": [_event("ca.decided", summary)]}

    def ca_route(s: CaseState) -> str:
        d = s.get("decision")
        if not d:
            return "ca_decide"
        return "ca_ims" if d["choice"] in CA_IMS else {"wait_supplier": "w2_wait", "follow_up": "w2_ask",
                                                        "cafe_visit": "w1_cafe"}.get(d["choice"], "ca_close")

    def ca_ims(s: CaseState):
        d, f = s["decision"], s["facts"]
        ctin, inum = d["record"]["key"].split("|", 1)
        act = {"ctin": ctin, "inum": inum, "action": CA_IMS[d["choice"]]}
        cut = None
        if d["choice"] in W4_OPTIONS:  # the input credit the CA declared to reduce, per tax head
            cut = {"accept_full": {h: Decimal(f[h]) for h in HEADS}, "accept_none": {h: Decimal("0") for h in HEADS},
                   "accept_part": None}[d["choice"]] or w4_amounts({"heads": {h: f[h] for h in HEADS}}, d)
            act["itc_reduce"] = {h: str(v) for h, v in cut.items()}
        r = portal.post("/mock-gstn/ims/save", json={"gstin": prof.gstin, "rtnprd": f["period"], "actions": [act]})
        if r.status_code != 200:  # the portal refused: the CA sees it and decides again
            return {"decision": None, "timeline": [_event("ims.save_failed", r.text)]}
        if cut is not None:
            out = (f"The CA accepted it in IMS, reducing input credit by {rupees(sum(cut.values(), Decimal('0')))} "
                   "(SIMULATED).")
            return {"outcome": out, "facts": {**f, "reduced": act["itc_reduce"]},
                    "timeline": [_event("ims.ca_saved", f"{inum} ACCEPTED, " + (
                        "reducing input credit by " + ", ".join(f"{h.upper()} {rupees(v)}" for h, v in cut.items() if v)
                        if any(cut.values()) else "with no reduction")),
                                 _event("case.closed", out)]}
        if s["workflow"] == "W4" and d["choice"] == "pending":
            out = f"The CA kept it Pending in IMS until {w4_deadlines(f)[1]:%d-%m-%Y} (SIMULATED)."
            return {"outcome": out, "timeline": [_event("ims.ca_saved", f"{inum} PENDING"), _event("case.closed", out)]}
        out = CA_OUTCOME[d["choice"]]
        return {"outcome": out, "timeline": [_event("ims.ca_saved", f"{inum} {CA_IMS[d['choice']]}"),
                                             _event("case.closed", out)]}

    def ca_close(s: CaseState):
        d = s["decision"]
        out = CA_OUTCOME.get(d["choice"]) or f"Closed by the CA: {d['reason'].strip()}"
        return {"outcome": out, "timeline": [_event("case.closed", out)]}

    # --- W4: a supplier's credit note ------------------------------------------------------------
    def w4_deadlines(f: dict) -> tuple[date | None, date | None]:
        """Decide before this period's GSTR-3B is filed; kept Pending, until the next period's GSTR-3B is due."""
        return (gstr3b_due(prof.scheme.value, prof.state_code, f["period"]),
                gstr3b_due(prof.scheme.value, prof.state_code, next_period(f["period"], prof.scheme.value)))

    def w4_ask(s: CaseState):
        f = s["facts"]
        start = (f"You recorded a credit note from {f['supplier']}" if f["in_register"] == "yes"
                 else f"{f['supplier']} sent a credit note")
        text = (f"{start}: {f['invoice_no']} dated {_dd(f['invoice_date'])}, GST {rupees(Decimal(f['tax']))}. "
                "Was it for goods you sent back, a discount, or do you not know about it?")
        return {"draft": message(s, text, after="w4_wait"), "asks": s["asks"] + 1}

    def w4_wait(s: CaseState):
        text = interrupt({"type": "reply", "from": s["facts"]["to"], "question": s["draft"]["text"]})
        return {"reply": text, "timeline": [_event("owner.replied", text)]}

    def w4_understand(s: CaseState):
        answer = classify(s["draft"]["text"], s["reply"])
        answer = answer if answer in W4_REASONS else "unclear"  # e.g. "arrived" says nothing about a credit note
        return {"answer": answer, "timeline": [_event("reply.understood", answer)]}

    def w4_route(s: CaseState) -> str:
        return "w4_ask" if s["answer"] == "unclear" and s["asks"] < MAX_ASKS else "handoff_draft"

    def w4_handoff(s: CaseState) -> dict:
        f = s["facts"]
        said = [e["summary"] for e in s.get("timeline", []) if e["kind"] == "owner.replied"]
        reason = s.get("answer") if s.get("answer") in W4_REASONS else "unclear"
        card = RULES.evaluate("itc.credit_note", date.fromisoformat(f["invoice_date"]), reason=reason,
                              filing=f["filing"])
        decide_by, pending_to = w4_deadlines(f)
        gst = rupees(Decimal(f["tax"]))
        rec = {"full": f"Accept, and reduce input credit by {gst}, once you confirm credit was taken on the "
                       "original bill.",
               "ca_check": "Check that the discount was agreed before the sale: a GST credit note for a discount "
                           "agreed later should not have been issued. From 1 Nov 2026 this check is no longer needed "
                           "(rule itc.credit_note@2).",
               "none_yet": "Keep it Pending until it is clear what the credit note is for."}[card.value["reduce"]]
        heard = "; then ".join(f'"{x}"' for x in said) or "no answer"
        unknown = [*card.value["check"]] + (["whether the shop already reversed this credit"]
                                            if f["already_reversed"] == "unknown" else [])
        dates = [d for d in (decide_by, pending_to) if d]
        text = (f"{f['supplier']} credit note {f['invoice_no']} dated {_dd(f['invoice_date'])}, GST {gst}, is in IMS. "
                f"In the purchase register: {f['in_register']}. The owner said: {heard} (read as: "
                f"{reason.replace('_', ' ')}). {card.explanation} Check before deciding: {'; '.join(unknown)}. "
                f"Recommended: {rec} "
                + (f"Decide before the GSTR-3B due {decide_by:%d-%m-%Y}; kept Pending, it can wait until "
                   f"{pending_to:%d-%m-%Y}, then it counts as accepted. " if decide_by and pending_to else "")
                + "Nothing is saved in IMS until the CA chooses.")
        extra = (*said, card.explanation, rec, *(f"{d:%d-%m-%Y}" for d in dates), "1 Nov 2026", "itc.credit_note@2")
        return draft(s, "ca_handoff", "CA", text, then="handoff", extra=extra)

    # --- W1: confirm the delivery ----------------------------------------------------------------
    def w1_ask(s: CaseState):
        f = s["facts"]
        text = (f"{f['supplier']} invoice {f['invoice_no']} dated {_dd(f['invoice_date'])} for "
                f"{rupees(Decimal(f['value']))} is on the GST portal, but we have no bill for it. "
                "Did this order arrive? Reply: arrived, still coming, or never ordered.")
        return {"draft": message(s, text, after="w1_wait"), "asks": s["asks"] + 1}

    def w1_cafe(s: CaseState):
        """The assisted path: a JanAI Café helper visits the shop and checks in person. Same question, same replies."""
        f = {**s["facts"], "to": CAFE_HELPER, "assisted": "JanAI Café", "receiver": s["facts"]["to"]}
        text = (f"Please visit {prof.trade_name} and check with the person who receives goods. {f['supplier']} "
                f"invoice {f['invoice_no']} dated {_dd(f['invoice_date'])} for {rupees(Decimal(f['value']))} is on "
                "the GST portal, but the shop has no bill for it. Did this order arrive? If it did, please photograph "
                "the bill. Reply: arrived, still coming, or never ordered.")
        return {"facts": f, "draft": message({**s, "facts": f}, text, after="w1_wait"), "asks": 1,
                "timeline": [_event("cafe.requested", f"The CA asked {CAFE_HELPER} to check in person")]}

    def w1_wait(s: CaseState):
        text = interrupt({"type": "reply", "from": s["facts"]["to"], "question": s["draft"]["text"]})
        return {"reply": text, "timeline": [_event("shop.replied", text)]}

    def w1_understand(s: CaseState):
        answer = w1_label(classify(s["draft"]["text"], s["reply"]))
        return {"answer": answer, "timeline": [_event("reply.understood", answer)]}

    def w1_route(s: CaseState) -> str:
        a = s["answer"]
        if a == "unclear":
            return "w1_ask" if s["asks"] < MAX_ASKS else "handoff_draft"
        return {"arrived": "w1_bill", "still_coming": "w1_ims"}.get(a, "handoff_draft")  # the rest: the CA decides

    def w1_bill(s: CaseState):
        f = s["facts"]
        text = f"Thank you. Please send a photo of the bill for {f['supplier']} invoice {f['invoice_no']}."
        return {"draft": message(s, text, after="done",
                                 outcome="Goods arrived; bill photo requested. It will be matched when it comes in.")}

    def w1_ims(s: CaseState):
        f = s["facts"]
        rule = RULES.evaluate("ims.treatment", period_start(f["period"]), doc_type="INV", action="PENDING")
        text = (f"Mark {f['supplier']} invoice {f['invoice_no']} ({rupees(Decimal(f['value']))}) as Pending in IMS: "
                f"the goods are still on the way. {rule.explanation}")
        return {"draft": draft(s, "ims_pending", "IMS (simulated portal)", text, then="ims_save",
                                extra=(rule.explanation,))}

    def ims_save(s: CaseState):
        f = s["facts"]
        r = portal.post("/mock-gstn/ims/save", json={"gstin": prof.gstin, "rtnprd": f["period"], "actions": [
            {"ctin": f["ctin"], "inum": f["invoice_no"], "action": "PENDING"}]})
        if r.status_code != 200:  # recover: the portal refused, so a person looks at it
            return {"timeline": [_event("ims.save_failed", r.text)]}
        return {"outcome": "Marked Pending in IMS until the goods arrive (SIMULATED).",
                "timeline": [_event("ims.pending_saved", f"{f['invoice_no']} Pending"), _event("case.closed", "pending")]}

    # --- W2: supplier correction -----------------------------------------------------------------
    def w2_problem(f: dict) -> str:
        """One bill and what is wrong with it, as the supplier reads it."""
        what = f"invoice {f['invoice_no']} dated {_dd(f['invoice_date'])}"
        if f["problem"] == MatchStatus.AMOUNT_MISMATCH.value:
            return f"{what}: you filed {' and '.join(filed_diffs(f))}."
        return (f"{what} (taxable {rupees(Decimal(f['taxable']))}, GST {rupees(Decimal(f['tax']))}) is not in our "
                "GSTR-2B.")

    def w2_ask(s: CaseState):
        f = s["facts"]
        head = f"Hello. This is {prof.trade_name} (GSTIN {prof.gstin})."
        group = s.get("group")
        # the first ask covers every bill of this supplier; a follow-up is about this bill only
        if group and not any(e["kind"] == "supplier.messaged" for e in s["timeline"]):
            text = "\n".join([f"{head} Please check these invoices.", *(f"Your {w2_problem(b)}" for b in group),
                              "Please report or correct them in your GSTR-1/IFF, or in GSTR-1A if that return is "
                              "already filed."])
            return {"draft": message(s, text, after="w2_wait", extra=tuple(v for b in group for v in b.values()))}
        how = ("Please correct it through GSTR-1A." if f["problem"] == MatchStatus.AMOUNT_MISMATCH.value else
               "Please report it in your GSTR-1/IFF, or in GSTR-1A if that return is already filed.")
        return {"draft": message(s, f"{head} Your {w2_problem(f)} {how}", after="w2_wait")}

    def w2_wait(s: CaseState):
        ev = interrupt({"type": "event", "waiting_for": "supplier to file GSTR-1A", "checks_done": s["checks"]})
        return {"timeline": [_event("event.received", (ev or {}).get("type", "tick"))]}

    def later_months(period: str) -> list[dict]:
        r = portal.get("/mock-gstn/gstr2b/later", params={"gstin": prof.gstin, "rtnprd": period})
        return r.json()["returns"] if r.status_code == 200 else []

    def w2_recheck(s: CaseState):
        f = s["facts"]
        bill = BookEntry.model_validate(s["bill"])
        records = data.portal_records_from_2b(gstr2b(f["period"]))
        m = next(m for m in reconcile([bill], records, RULES, period_start(f["period"])) if m.book_id == bill.id)
        checks = s["checks"] + 1
        if m.status != MatchStatus.MATCHED:
            # reported late, or the amount corrected through GSTR-1A: either shows up in a later month's GSTR-2B
            for later in later_months(f["period"]):
                recs = data.portal_records_from_2b(later, amended=True)
                lm = next(x for x in reconcile([bill], recs, RULES, period_start(f["period"])) if x.book_id == bill.id)
                if lm.status == MatchStatus.MATCHED:
                    prd = later["data"]["rtnprd"]
                    outcome = (f"The supplier reported it late: it is in the GSTR-2B for {prd[:2]}-{prd[2:]} "
                               f"({lm.tier}). Claim the credit in that month's return."
                               if f["problem"] == MatchStatus.MISSING_IN_2B.value else
                               f"Supplier fixed it: the corrected invoice is in the GSTR-2B for {prd[:2]}-{prd[2:]} "
                               f"({lm.tier}), so the credit comes in that month's return.")
                    return {"checks": checks, "outcome": outcome,
                            "timeline": [_event("portal.checked", f"check {checks}: in GSTR-2B {prd[:2]}-{prd[2:]}"),
                                         _event("case.closed", outcome)]}
        if m.status != MatchStatus.MATCHED:
            return {"checks": checks, "timeline": [_event("portal.checked", f"check {checks}: {m.status.value}")]}
        rec = next(p for p in records if f"{p.ctin}|{p.inum}" == m.portal_key)
        flow = RULES.evaluate("itc.gstr1a_flow", rec.supfildt or now(), original_period=f["period"],
                              gstr1a_filed_on=rec.supfildt or now())
        outcome = f"Supplier fixed it; the bill now matches ({m.tier}). {flow.explanation}"
        return {"checks": checks, "outcome": outcome,
                "timeline": [_event("portal.checked", f"check {checks}: matched"), _event("case.closed", outcome)]}

    def w2_route(s: CaseState) -> str:
        if s.get("outcome"):
            return END
        return "w2_wait" if s["checks"] < MAX_CHECKS else "handoff_draft"

    # --- W3: keep purchase evidence --------------------------------------------------------------
    def w3_assess(s: CaseState):
        f = s["facts"]
        st = portal.get(f"/mock-gstn/suppliers/{f['ctin']}").json()
        if st["status"] != "Cancelled":
            return {"outcome": "Supplier is active; no purchases exposed.",
                    "timeline": [_event("portal.checked", "supplier active"), _event("case.closed", "nothing exposed")]}
        eff = date.fromisoformat(st["effective_from"])
        exposed = {norm_inv(b.invoice_no): b for b in books()
                   if gstin.check(b.supplier_gstin_raw).gstin == f["ctin"] and b.invoice_date >= eff}
        bills = sorted(exposed.values(), key=lambda b: b.invoice_date)
        g2b = gstr2b(f["period"])
        snaps = [snapshots.take(b, g2b) for b in bills]
        today = now()
        packs = [RULES.evaluate("itc.evidence_pack", today, state_code=prof.state_code,
                                present=["invoice"] + (["bank_payment"] if b.paid_on else [])) for b in bills]
        total = sum((b.tax for b in bills), Decimal("0"))
        name = bills[0].supplier_name if bills else f["ctin"]
        lines = [f"{name} ({f['ctin']}): registration cancelled with effect from {_dd(eff.isoformat())}, a past date. "
                 f"{len(bills)} bills dated on or after that are exposed; GST on them {rupees(total)}."]
        card = RULES.get("itc.evidence_pack", today).params
        docs = {**card["documents"], **card.get("other_proof", {})}
        seen = []  # what the portal showed and when; a snapshot taken now says nothing about the purchase date
        rows = []
        for b, sn, p in zip(bills, snaps, packs):
            obs = ist_date(sn["taken_at"])
            prd = f"{sn['gstr2b_period'][:2]}-{sn['gstr2b_period'][2:]}"
            seen += [prd, obs]
            have = "; ".join(docs[k] for k in docs if k not in p.value["missing"])
            rows.append((b, sn, prd, obs, have))
        same = len({(prd, obs, have) for _, _, prd, obs, have in rows}) == 1  # one shared line instead of the same words per bill
        for b, sn, prd, obs, have in rows:
            tail = "" if same else (f" GSTR-2B for {prd}, observed {obs} (SIMULATED). "
                                    f"Status on the purchase date: not available. Available: {have}.")
            lines.append(f"- {b.invoice_no} dated {_dd(b.invoice_date.isoformat())}, GST {rupees(b.tax)}: "
                         f"{'reported' if sn['in_gstr2b'] else 'not reported'} (snapshot {sn['sha256'][:12]}).{tail}")
        if same and rows:
            _, _, prd, obs, have = rows[0]
            lines.append(f"All of the above: GSTR-2B for {prd}, observed {obs} (SIMULATED). "
                         f"Status on the purchase date: not available. Available for every bill: {have}.")
        missing = list(dict.fromkeys(k for p in packs for k in p.value["missing"]))
        lines += list(dict.fromkeys(p.explanation for p in packs))  # same explanation for many bills: say it once
        extra = (st["effective_from"], str(len(bills)), rupees(total), *(rupees(b.tax) for b in bills),
                 *(b.invoice_no for b in bills), *(b.invoice_date.isoformat() for b in bills),
                 *(sn["sha256"][:12] for sn in snaps), *(p.explanation for p in packs), *seen)
        evidence = [{"doc": k, "have": sum(k not in p.value["missing"] for p in packs), "of": len(bills),
                     "named_in_judgment": k in card["documents"]} for k in docs]
        return {"snapshots": snaps, "missing": missing, "evidence": evidence, "facts": {**f, "supplier": name, "effective_from": st["effective_from"],
                                                                                    "exposed_tax": str(total)},
                "draft": draft(s, "ca_handoff", "CA", "\n".join(lines), then="handoff", extra=extra),
                "timeline": [_event("portal.checked", f"cancelled from {st['effective_from']}; {len(bills)} bills exposed")]}

    g = StateGraph(CaseState)
    for name, fn in [("open_case", open_case), ("approve", approve), ("declined", declined), ("send", send),
                     ("done", done), ("handoff_draft", handoff_draft), ("handoff", handoff),
                     ("w1_ask", w1_ask), ("w1_cafe", w1_cafe), ("w1_wait", w1_wait), ("w1_understand", w1_understand), ("w1_bill", w1_bill),
                     ("w1_ims", w1_ims), ("ims_save", ims_save),
                     ("w2_ask", w2_ask), ("w2_wait", w2_wait), ("w2_recheck", w2_recheck), ("w3_assess", w3_assess),
                     ("w4_ask", w4_ask), ("w4_wait", w4_wait), ("w4_understand", w4_understand),
                     ("ca_decide", ca_decide), ("ca_ims", ca_ims), ("ca_close", ca_close)]:
        g.add_node(name, fn)
    g.add_edge(START, "open_case")
    g.add_conditional_edges("open_case", lambda s: {"W1": "w1_ask", "W2": "w2_ask", "W3": "w3_assess",
                                                       "W4": "w4_ask"}[s["workflow"]])
    for n in ("w1_ask", "w1_cafe", "w1_bill", "w1_ims", "w2_ask", "w4_ask", "handoff_draft"):
        g.add_edge(n, "approve")
    g.add_conditional_edges("approve", lambda s: s["draft"]["then"] if s["approved"] else "declined")
    g.add_conditional_edges("send", lambda s: s["draft"]["after"])
    g.add_edge("w1_wait", "w1_understand")
    g.add_conditional_edges("w1_understand", w1_route)
    g.add_conditional_edges("ims_save", lambda s: END if s.get("outcome") else "handoff_draft")
    g.add_edge("w4_wait", "w4_understand")
    g.add_conditional_edges("w4_understand", w4_route)
    g.add_edge("w2_wait", "w2_recheck")
    g.add_conditional_edges("w2_recheck", w2_route)
    g.add_conditional_edges("w3_assess", lambda s: END if s.get("outcome") else "approve")
    g.add_edge("handoff", "ca_decide")
    g.add_conditional_edges("ca_decide", ca_route)
    g.add_conditional_edges("ca_ims", lambda s: END if s.get("outcome") else "ca_decide")
    for n in ("declined", "done", "ca_close"):
        g.add_edge(n, END)
    return g.compile(checkpointer=checkpointer)


class Agent:
    """Open cases, see what each one waits for, and answer it. `db` is a SQLite path (":memory:" for tests)."""

    def __init__(self, portal: httpx.Client, db: str = ":memory:",
                 classify: Callable[[str, str], str] = reply_mod.classify, today: date | None = None,
                 translate: Callable[[str, str], str] = language.translate,
                 deliver: Callable[[dict], str] | None = None, profile: TaxpayerProfile | None = None,
                 meter_prefix: str = "", books: Callable[[], list[BookEntry]] | None = None):
        """`meter_prefix` (e.g. the client id) keeps each client's cases apart in the cost meter. `deliver` sends an approved message on a real channel and says how; None keeps it simulated.
        `profile` is the client's own business (the sample shop if None); `books` gives its bills."""
        self.conn = sqlite3.connect(db, check_same_thread=False)
        self.graph = build(portal, classify, today, SqliteSaver(self.conn), translate, deliver, profile, books)
        self.meter_prefix = meter_prefix

    @staticmethod
    def _cfg(case_id: str) -> dict:
        return {"configurable": {"thread_id": case_id}}

    def open(self, case: dict) -> dict:
        if not self.graph.get_state(self._cfg(case["case_id"])).values:  # never open the same case twice
            if case.get("group"):
                case = {**case, "group": self._grouped(case)}
            with meter.on_case(self.meter_prefix + case["case_id"]):
                self.graph.invoke(case, self._cfg(case["case_id"]))
        return self.view(case["case_id"])

    def _grouped(self, case: dict) -> list[dict]:
        """The supplier's bills this case's message may list: not one already asked about on its own."""
        keep = []
        for bill in case["group"]:
            seen = self.graph.get_state(self._cfg(bill["case_id"])).values
            if bill["case_id"] == case["case_id"] or not seen or any(
                    b["case_id"] == case["case_id"] for b in seen.get("group") or []):
                keep.append(bill)
        return keep if len(keep) > 1 else []

    def shared(self, case_id: str) -> list[str]:
        """Other cases waiting on this case's exact text (one supplier, one message): one answer covers them all."""
        w = self.view(case_id)["waiting"]
        if not w or w["type"] != "approval":
            return []
        group = self.graph.get_state(self._cfg(case_id)).values.get("group") or []
        return [b["case_id"] for b in group if b["case_id"] != case_id and (o := self.view(b["case_id"])["waiting"])
                and o["type"] == "approval" and o["sha256"] == w["sha256"]]

    def answer(self, case_id: str, value) -> dict:
        with meter.on_case(self.meter_prefix + case_id):
            self.graph.invoke(Command(resume=value), self._cfg(case_id))
        return self.view(case_id)

    def approve(self, case_id: str, yes: bool = True, sha256: str | None = None, by: str | None = None,
                by_hand: bool = False) -> dict:
        """`sha256` is the hash of the text the person saw; a different one means the page is stale. `by` says who
        pressed it, and where (kept in the case's history). `by_hand`: they send the text themselves, so Vouchsafe
        records it as sent and sends nothing. A message shared by several bills is answered once for all and sent once."""
        w = self.view(case_id)["waiting"]
        if not w or w["type"] != "approval":
            raise ValueError(f"{case_id} is not waiting for an approval")
        if sha256 is not None and sha256 != w["sha256"]:
            raise ValueError("the text changed since it was shown")
        others, ans = self.shared(case_id), {"approve": yes, "sha256": w["sha256"], **({"by": by} if by else {})}
        v = self.answer(case_id, {**ans, "by_hand": by_hand})
        for other in others:
            self.answer(other, {**ans, "sent_with": v["facts"]["invoice_no"] if yes else None})
        return v

    def decide(self, case_id: str, choice: str, note: str = "", reason: str = "", not_applicable=(),
               sha256: str | None = None, amounts: dict | None = None) -> dict:
        """The CA's decision on a handed-over case. Raises ValueError (and changes nothing) if it can't be taken."""
        w = self.view(case_id)["waiting"]
        if not w or w["type"] != "ca_decision":
            raise ValueError(f"{case_id} is not waiting for the CA")
        ans = {"choice": choice, "note": note, "reason": reason, "not_applicable": list(not_applicable),
               "sha256": w["sha256"] if sha256 is None else sha256, "amounts": dict(amounts or {})}
        why = ca_problem(w, ans)
        if why:
            raise ValueError(why)
        return self.answer(case_id, ans)

    def retry(self, case_id: str) -> dict:
        """Run the step that failed again (e.g. the LLM was busy while reading a reply)."""
        with meter.on_case(self.meter_prefix + case_id):
            self.graph.invoke(None, self._cfg(case_id))
        return self.view(case_id)

    def stuck(self, case_id: str) -> bool:
        """A step failed: the case neither waits nor has ended."""
        st = self.graph.get_state(self._cfg(case_id))
        return bool(st.next) and not st.interrupts

    def view(self, case_id: str) -> dict:
        st = self.graph.get_state(self._cfg(case_id))
        v = st.values
        return {"case_id": case_id, "workflow": v.get("workflow"),
                "waiting": st.interrupts[0].value if st.interrupts else None,
                "outcome": v.get("outcome"), "facts": v.get("facts", {}), "timeline": v.get("timeline", []), "outbox": v.get("outbox", []),
                "snapshots": v.get("snapshots", []), "evidence": v.get("evidence", [])}

    def close(self) -> None:
        self.conn.close()
