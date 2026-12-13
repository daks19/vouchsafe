"""The owner's view: a few status cards for the shop owner, in their own language, on a cheap phone.

Every figure is computed here in Python (from the cases, the matcher and the rule cards); the model never writes one.
Each line goes out in the owner's language: the recorded translation in `owner_lines.json` when there is one (they
work offline and cost nothing), else the live one. Either way it must carry exactly the English line's figures
(`guard.same_figures`), or the card is shown in English with a note saying so. Nothing here sends or files anything:
Send / Don't send go through the case's own hash-bound approval.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Callable

from gstagent import guard, language, readback
from gstagent.agent.graph import RULES
from gstagent.llm import LLMError
from gstagent.models import TaxpayerProfile
from gstagent.rules.logic import rupees

# masked English line -> {language: masked translation}; figures are [[N1]], [[N2]]... (language.mask_figures)
RECORDED: dict[str, dict[str, str]] = json.loads(Path(__file__).with_name("owner_lines.json").read_text(encoding="utf-8"))

DUE = "Your next GST return, {}, is due on {}. Days left: {}."
LATE = "Your GST return {} was due on {}. Days late: {}. Please call your CA today."
HELD = "Bills held back, not claimed for now: {}."
NONE_HELD = "No bills are held back right now."
WHY = {"no_bill": "On the GST portal, but you have no bill: {}.",
       "not_reported": "The supplier has not reported the bill yet: {}.",
       "amount_differs": "The supplier filed a different amount: {}.",
       "cancelled": "The supplier's registration was cancelled: {}."}
MONEY = "GST credit not claimed for now: {}. Your CA checks each bill before claiming it."
NO_MONEY = "No GST credit is held back right now."
WAITING = "Messages waiting for your yes: {}."
NONE_WAITING = "No messages are waiting for you."
APPROVE = "Vouchsafe wrote this message. Nothing is sent unless you press Send."
READBACK = "Your CA has prepared what will be filed in your name. Please check it."
MORNING = "Good morning. Your GST update for today:"
TOP = "The largest part is with one supplier: {}. Bills: {}."
ASKED = "We last asked them on {}."
NOT_ASKED = "We have not asked them yet."
HOLD = "If you pay them before this is fixed, you may keep back the GST part: {}."
LABELS = {"listen": "Listen", "transcript_only": "Transcript only", "stop": "Stop", "send": "Send",
          "dont_send": "Don't send", "yes": "Yes, this is right", "said_yes": "You said yes.", "sent": "Sent.",
          "not_sent": "Not sent."}
LINES = [MORNING, TOP, ASKED, NOT_ASKED, HOLD, DUE, LATE, HELD, NONE_HELD, *WHY.values(), MONEY, NO_MONEY, WAITING, NONE_WAITING, APPROVE, READBACK,
         *LABELS.values()]


def return_due(period: str, profile: TaxpayerProfile) -> tuple[str, date] | None:
    """The return that settles this period's credit, and its due date, from the filing-calendar rule card."""
    mm, yyyy = int(period[:2]), int(period[2:])
    if profile.scheme.value == "regular_qrmp":
        mm = -(-mm // 3) * 3  # the quarter's last month: its GSTR-3B covers the whole quarter
    cal = RULES.evaluate("gst.filing_calendar", date(yyyy, mm, 1), scheme=profile.scheme.value,
                         state_code=profile.state_code, period=f"{mm:02d}{yyyy}").value
    return next(((form, d) for form, d in (("GSTR-3B", cal.get("gstr3b")), ("CMP-08", cal.get("cmp08"))) if d), None)


def _card(cid: str, lines: list[str], facts: list, **more) -> dict:
    text = " ".join(lines)
    g = guard.check(text, facts)
    if not g.ok:
        raise ValueError(f"number guard blocked the owner's {cid} card: {g.unknown}")
    return {"id": cid, "figure": None, "money": False, "date": None, "message": None, **more, "lines": lines}


def status(period: str, matches: list, bills: dict, cases: list[dict], profile: TaxpayerProfile, today: date,
           approvals: list[tuple[str, dict]] = (), shown_readback: dict | None = None,
           names: dict[str, str] | None = None) -> list[dict]:
    """The owner's cards in English. `cases`: each case's view, as for the read-back; `approvals`: (case id, what it
    waits for) of each draft waiting for the owner's yes; `shown_readback`: the read-back, once the CA prepared it."""
    cards = []
    if due := return_due(period, profile):
        form, d = due
        left, when = (d - today).days, f"{d:%d-%m-%Y}"
        line = DUE.format(form, when, left) if left >= 0 else LATE.format(form, when, -left)
        due_line, due_facts = line, [form, when, abs(left)]
        cards.append(_card("due", [line], due_facts, figure=str(abs(left)), date=d.isoformat(), late=left < 0))
    # held back: bills in the books a case holds; a portal invoice with no bill is not in the books (credit.py)
    items = readback.items(matches, bills, cases)[1]
    held = [i for i in items if i["kind"] not in ("later", "no_bill")]
    n = sum(i["bills"] for i in held)
    why = {k: sum(i["bills"] for i in held if i["kind"] == k) for k in WHY if k != "no_bill"}
    cards.append(_card("held", [HELD.format(n), *(WHY[k].format(c) for k, c in why.items() if c)] if n else [NONE_HELD],
                       [n, *why.values()], figure=str(n)))
    if no_bill := sum(i["bills"] for i in items if i["kind"] == "no_bill"):
        cards.append(_card("no_bill", [WHY["no_bill"].format(no_bill)], [no_bill], figure=str(no_bill)))
    at_risk = sum((i["amount"] for i in held), Decimal("0"))
    money_line = MONEY.format(rupees(at_risk)) if at_risk else NO_MONEY
    cards.append(_card("money", [money_line], [at_risk], figure=str(at_risk), money=True))
    cards.insert(0, _morning(held, at_risk, due_line, due_facts, money_line, names or {}))
    texts: dict[str, list] = {}  # one card per message: a supplier's bills share one
    for cid, w in approvals:
        texts.setdefault(w["sha256"], []).append((cid, w))
    cards.append(_card("waiting", [WAITING.format(len(texts))] if texts else [NONE_WAITING], [len(texts)],
                       figure=str(len(texts))))
    about = {c["case_id"]: c["facts"] for c in cases}
    for same in texts.values():
        cid, w = same[0]
        f = about.get(cid, {})
        invoices = ", ".join(sorted(n for c, _ in same if (n := about.get(c, {}).get("invoice_no"))))
        cards.append(_card(f"approve:{cid}", [APPROVE], [], case_id=cid, invoice_no=invoices or None, supplier=f.get("supplier"), message={
            k: w.get(k) for k in ("text", "text_en", "lang", "to", "action", "note", "sha256")}))
    if shown_readback:
        cards.append(_card("readback", [READBACK], [], confirmed=shown_readback["confirmed"], message={
            k: shown_readback.get(k) for k in ("text", "text_en", "lang", "note", "sha256")}))
    return cards


def _morning(held: list[dict], at_risk: Decimal, due_line: str | None, due_facts: list, money_line: str,
             names: dict[str, str]) -> dict:
    """The owner's first card: the date, the credit held, and the supplier holding the largest part (from the same held
    items as the money card, so it is never more than that card). The supplier's name stays outside the translated lines."""
    by: dict[str, dict] = {}
    for i in held:
        f = i["case"]["facts"]
        name = f.get("supplier") or names.get(f.get("ctin"), "")
        if name:
            t = by.setdefault(name, {"at_risk": Decimal("0"), "bills": 0, "asked": []})
            t["at_risk"] += i["amount"]
            t["bills"] += i["bills"]
            t["asked"] += [e["at"] for e in i["case"]["timeline"] if e["kind"] == "supplier.messaged"]
    lines, facts, supplier = [MORNING, *([due_line] if due_line else []), money_line], [*due_facts, at_risk], None
    top = max(by.items(), key=lambda kv: (kv[1]["at_risk"], kv[0]), default=None)
    if top and top[1]["at_risk"] > 0:
        supplier, t = top[0], top[1]
        lines.append(TOP.format(rupees(t["at_risk"]), t["bills"]))
        facts += [t["at_risk"], t["bills"]]
        if t["asked"]:
            on = f"{date.fromisoformat(max(t['asked'])[:10]):%d-%m-%Y}"
            lines.append(ASKED.format(on))
            facts.append(on)
        else:
            lines.append(NOT_ASKED)
        lines.append(HOLD.format(rupees(t["at_risk"])))
    return _card("morning", lines, facts, supplier=supplier)


def note_text(card: dict) -> str:
    """What the CA's Send puts on the owner's phone: the card's lines, then the supplier's name."""
    return "\n".join(card["lines"] + ([card["supplier"]] if card.get("supplier") else []))


def note_sha(card: dict) -> str:
    """The hash a send must carry: of the exact text and language the CA saw."""
    return hashlib.sha256(json.dumps({"text": note_text(card), "lang": card["lang"]}, sort_keys=True).encode()).hexdigest()


def say(line: str, lang: str, translate: Callable[[str, str], str]) -> str:
    """One line in `lang`: recorded if we have it, else live. Raises LLMError if neither carries the same figures."""
    if lang == "en-IN":
        return line
    masked, figs = language.mask_figures(line)
    rec = RECORDED.get(masked, {}).get(lang)
    out = language.unmask(rec, figs) if rec else translate(line, lang)
    if not guard.same_figures(line, out):  # none added, dropped or repeated
        raise LLMError(f"the {language.LANGUAGES.get(lang, lang)} version did not carry the same numbers")
    return out


def in_language(cards: list[dict], lang: str, translate: Callable[[str, str], str]) -> dict:
    """Each card's lines in the owner's language (a card is all in one language: English if any line fails),
    with the page's own button words."""
    name = language.LANGUAGES.get(lang, lang)
    out = []
    for c in cards:
        try:
            lines = [say(x, lang, translate) for x in c["lines"]]
        except LLMError as e:
            out.append({**c, "lang": "en-IN", "lines_en": None, "note": f"Shown in English: no {name} version yet ({e})."})
        else:
            out.append({**c, "lang": lang, "lines": lines, "lines_en": c["lines"] if lang != "en-IN" else None,
                        "note": None})
    labels = {}
    for k, v in LABELS.items():
        try:
            labels[k] = {"text": say(v, lang, translate), "lang": lang}
        except LLMError:
            labels[k] = {"text": v, "lang": "en-IN"}
    return {"lang": lang, "cards": out, "labels": labels}


def spoken(card: dict) -> tuple[str, str]:
    """What ▶ Listen reads: the message itself on an approval or read-back card, else the card's lines."""
    if card["message"]:
        return card["message"]["text"], card["message"]["lang"]
    return " ".join(card["lines"]), card["lang"]
