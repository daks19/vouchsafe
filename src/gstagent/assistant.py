"""Ask Vouchsafe: the CA's questions about one client's month, answered only from figures Vouchsafe computed.

The AI (or, offline, a keyword match) only picks which question was asked and which supplier or invoice it is about.
Every answer is written here from the computed figures, passes the number guard, and links to the page it came from.
It never files, pays, sends or decides: asked to, it says who does and where.
"""

from __future__ import annotations

import json
import re
from urllib.parse import quote
from datetime import date
from decimal import Decimal

from gstagent import guard
from gstagent.language import mask_ids
from gstagent.llm import LLMError, ask_json
from gstagent.rules.logic import rupees

INTENTS = {
    "brief": "a compliance briefing for this client, including cases needing attention, credit and return date",
    "open_total": "how much GST credit is in question on open cases",
    "claim": "how much input tax credit can be claimed this month",
    "needs_me": "which cases need the CA now",
    "case": "where one supplier's or invoice's case stands (name the supplier or invoice)",
    "missing": "which bills the suppliers have not reported in GSTR-2B",
    "due": "when the next return is due",
    "act": "asks Vouchsafe itself to file, pay, submit, accept, reject or send something",
    "other": "anything else",
}
SUGGEST = ["How much GST is in question?", "How much can we claim this month?", "What needs me now?",
           "Which bills are missing in GSTR-2B?", "When is the next return due?"]
STATUS = {"waiting_approval": "waiting for your approval", "waiting_reply": "waiting for the shop's reply",
          "waiting_supplier": "waiting for the supplier", "waiting_ca": "waiting for your decision",
          "needs_retry": "a step failed and needs Try again", "resolved": "resolved", "declined": "declined"}
YOU = ("waiting_approval", "waiting_ca", "needs_retry")
SCHEMA = {"type": "object", "properties": {"intent": {"type": "string", "enum": list(INTENTS)},
                                           "name": {"type": "string"}},
          "required": ["intent", "name"], "additionalProperties": False}
WORDS = [  # offline: the first that matches wins (English and common Hinglish words)
    ("act", r"\b(file|pay|submit|reject|accept|send|approve it|do it)\b"),
    ("brief", r"\b(briefing|monthly review|daily brief|compliance summary)\b"),
    ("due", r"\b(due|deadline|last date|when)\b"),
    ("needs_me", r"\b(need|needs|pending|waiting on me|todo|to do|my turn|urgent)\b"),
    ("missing", r"\b(missing|not reported|not in (gstr-?)?2b|unreported)\b"),
    ("claim", r"\b(claim|claimable|itc|input credit|input tax)\b"),
    ("open_total", r"\b(at stake|at risk|in question|how much|total)\b"),
]


def route(question: str, ctx: dict, live: bool) -> tuple[str, dict | None]:
    """(intent, the case it is about). Live: the AI picks from INTENTS; it sees the question and supplier names only."""
    case = _cases(question, ctx)
    if question.strip().lower() == "give me my compliance briefing":
        return "brief", None  # deterministic shortcut, even when the AI is unavailable
    if live:
        names = sorted({c["supplier"] for c in ctx["cases"] if c["supplier"]})
        text = ask_json([{"type": "text", "text": (
            "A CA asks about one client's GST month. The question may be in any Indian language or English. "
            "Pick the one intent it asks for:\n" + "\n".join(f"- {k}: {v}" for k, v in INTENTS.items())
            + f"\nSuppliers of this client: {', '.join(names) or 'none'}.\n"
            "name: the supplier name or invoice number it is about, exactly as listed or written, else empty.\n\n"
            "Question:\n" + mask_ids(question)[0])}], SCHEMA, effort="low")
        try:
            r = json.loads(text)
        except json.JSONDecodeError as e:
            raise LLMError(f"the question type was not JSON: {e}") from e
        intent = r.get("intent") if r.get("intent") in INTENTS else "other"
        found = _cases(r.get("name") or "", ctx) or case
        return ("case" if intent == "other" and found else intent), found if intent in ("case", "other", "act") else None
    q = question.lower()
    act = re.search(WORDS[0][1], q)
    if case and not act:
        return "case", case
    return next((k for k, pat in WORDS if re.search(pat, q)), "other"), case


COMMON = {"traders", "trading", "works", "packaging", "private", "limited", "electricals", "logistics", "steel", "company"}


def _cases(text: str, ctx: dict) -> list[dict]:
    """The cases a question names: by invoice number, else every case of a supplier named by a distinctive word."""
    t = text.lower()
    if not t.strip():
        return []
    by_invoice = [c for c in ctx["cases"] if c["invoice_no"] and c["invoice_no"].lower() in t]
    if by_invoice:
        return by_invoice
    def named(c):
        words = [w for w in re.findall(r"[a-z]{4,}", (c["supplier"] or "").lower()) if w not in COMMON]
        return any(re.search(rf"\b{w}\b", t) for w in words)
    return [c for c in ctx["cases"] if named(c)]


def answer(question: str, ctx: dict, live: bool) -> dict:
    """{intent, text, links}: text written from ctx only, checked by the number guard."""
    intent, case = route(question, ctx, live)
    text, links = WRITE[intent](ctx, case)
    allowed = _figures(ctx)
    if not guard.check(text, allowed).ok:  # every figure is ctx's own, so this only trips on a bug here
        text, links = "I can't answer that from this client's figures.", []
    sources, rows = _extras(intent, ctx, case)
    if text.startswith("I can't answer that from"):
        sources, rows = [], None
    return {"intent": intent, "text": text, "links": links, "suggest": SUGGEST if intent == "other" else [],
            "sources": sources, "rows": rows, "scope": {"period": f"{ctx['period'][:2]}-{ctx['period'][2:]}"}}


def _table(columns: list[str], rows: list[list[str]], hrefs: list[str | None]) -> dict:
    return {"columns": columns, "rows": rows, "hrefs": hrefs}


def _extras(intent: str, ctx: dict, cs) -> tuple[list[dict], dict | None]:
    """The records an answer rests on, and its rows as a small table. Every value is already in `ctx`."""
    page = lambda label, href: {"label": label, "href": href, "kind": "page"}
    if intent == "brief":
        records = [source for key in ("needs_me", "open_total", "claim", "due")
                   for source in _extras(key, ctx, None)[0]]
        return list({r["href"]: r for r in records}.values()), None
    if intent == "needs_me":
        mine = [c for c in ctx["cases"] if c["status"] in YOU]
        rows = [[c["title"], c["reason"], rupees(c["stake"]) if c["stake"] is not None else "–"] for c in mine[:5]]
        return ([{"label": c["title"], "href": c["href"], "kind": "case"} for c in mine[:5]],
                _table(["Supplier and invoice", "Why", "GST at stake"], rows, [c["href"] for c in mine[:5]]) if rows else None)
    if intent == "missing":
        m = ctx["missing"][:6]
        rows = [[f"{x['supplier']}", x["invoice_no"], rupees(x["tax"])] for x in m]
        return ([page("Still missing", "#missing")],
                _table(["Supplier", "Invoice", "GST"], rows, [f"#missing?row={quote(x['invoice_no'], safe='/')}" for x in m]) if rows else None)
    if intent == "due":
        return [{"label": "Rule: GST filing calendar", "href": "#deadlines", "kind": "rule"}], None
    if intent == "open_total":
        parts = ctx.get("parts") or {}
        names = {"held": "Held back", "portal_only": "On the portal, no bill"}
        rows = [[names[k], _n(v["bills"], "bill" if k == "held" else "invoice"), rupees(v["gst"])]
                for k, v in parts.items() if v["bills"]]
        if rows:  # the total the answer states, so the table adds up to it
            rows.append(["Total at stake", _n(sum(v["bills"] for v in parts.values()), "line"), rupees(ctx["at_stake"])])
        return ([page("Return pack", "#return-pack")],
                _table(["What", "Lines", "GST"], rows, ["#return-pack"] * len(rows)) if rows else None)
    if intent == "claim":
        return [page("Return pack", "#return-pack")], None
    if intent == "case":
        return [{"label": c["title"], "href": c["href"], "kind": "case"} for c in (cs or [])[:3]], None
    return [], None  # act, other: no record backs it


def _figures(ctx: dict) -> list:
    out = [ctx["period"], len(ctx["cases"]), ctx["claim_bills"], ctx["claim_tax"], ctx["at_stake"], len(ctx["missing"])]
    out += [x for c in ctx["cases"] for x in (c["invoice_no"], c["stake"], c["reason"], c["supplier"])]
    out += [x for m in ctx["missing"] for x in (m["invoice_no"], m["tax"])]
    mine = sum(1 for c in ctx["cases"] if c["status"] in YOU)
    out += [mine, max(mine - 5, 0), sum(1 for c in ctx["cases"] if c["stake"] is not None)]
    for part in (ctx.get("parts") or {}).values():
        out += [part["gst"], part["bills"]]
    out += ["GSTR-2B", "GSTR-3B", "CMP-08"]  # form names the answers use
    if ctx["due"]:
        out += [ctx["due"][0], _dmy(ctx["due"][1]), abs((ctx["due"][1] - ctx["today"]).days)]
    return [x for x in out if x is not None]


def _dmy(d: date) -> str:
    return d.strftime("%d-%m-%Y")


def _n(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _open_total(ctx, _):
    open_ = [c for c in ctx["cases"] if c["stake"] is not None]
    if not open_:
        return "No open case has GST at stake right now.", [{"label": "Cases", "href": "#cases"}]
    text = f"{rupees(ctx['at_stake'])} of GST is at stake on {_n(len(open_), 'open case')}"
    held, portal = (ctx["parts"] or {}).get("held"), (ctx["parts"] or {}).get("portal_only")
    said = [f"{rupees(held['gst'])} held back on {_n(held['bills'], 'bill')}" if held and held["bills"] else None,
            f"{rupees(portal['gst'])} on {_n(portal['bills'], 'invoice')} on the portal with no shop bill"
            if portal and portal["bills"] else None]
    said = [x for x in said if x]
    text += (": " + " and ".join(said) + "." if said else ".")
    return text, [{"label": "Cases", "href": "#cases"}, {"label": "What these mean (Return pack)", "href": "#return-pack"}]


def _claim(ctx, _):
    return (f"{rupees(ctx['claim_tax'])} on {_n(ctx['claim_bills'], 'bill')} match GSTR-2B and no open case holds "
            "them back. The CA checks before claiming; nothing is filed here.",
            [{"label": "Return pack", "href": "#return-pack"}])


def _needs_me(ctx, _):
    mine = [c for c in ctx["cases"] if c["status"] in YOU]
    if not mine:
        return "Nothing waits on you right now.", [{"label": "Today", "href": "#today"}]
    lines = [f"{_n(len(mine), 'case')} need you:"] + [f"- {c['title']}: {c['reason']}" for c in mine[:5]]
    if len(mine) > 5:
        lines.append(f"- and {len(mine) - 5} more on Today.")
    return "\n".join(lines), [{"label": c["title"], "href": c["href"]} for c in mine[:5]]


def _case_answer(ctx, cs):
    if not cs:
        return ("Which supplier or invoice? Name one, for example "
                f"{ctx['cases'][0]['title']}." if ctx["cases"] else "This client has no cases."), []
    def one(c):
        stake = f" {c['stake_label']}: {rupees(c['stake'])}." if c["stake"] is not None else ""
        return f"{c['title']}: {STATUS.get(c['status'], c['status'])}. {c['reason']}{stake}"
    text = one(cs[0]) if len(cs) == 1 else "\n".join(f"- {one(c)}" for c in cs[:3])
    return text, [{"label": f"Open {c['title']}", "href": c["href"]} for c in cs[:3]]


def _missing(ctx, _):
    m = ctx["missing"]
    if not m:
        return "Every bill in the books is in GSTR-2B.", [{"label": "Reconciliation", "href": "#reconcile"}]
    lines = [f"{_n(len(m), 'bill')} not reported in GSTR-2B:"] + [f"- {x['supplier']} {x['invoice_no']}, GST {rupees(x['tax'])}" for x in m[:6]]
    return "\n".join(lines), [{"label": "Still missing", "href": "#missing"}]


def _due(ctx, _):
    if not ctx["due"]:
        return "I don't have the return due date for this client.", [{"label": "Deadlines", "href": "#deadlines"}]
    form, d = ctx["due"]
    left = (d - ctx["today"]).days
    when = f"{left} days left" if left >= 0 else f"{-left} days ago"
    return f"{form} for this period is due on {_dmy(d)} ({when}).", [{"label": "Deadlines", "href": "#deadlines"}]


def _act(ctx, cs):
    return ("I can't do that. Vouchsafe prepares: you approve each message on its case, the CA decides IMS actions, "
            "and you or the owner file and pay on the GST portal.",
            [{"label": f"Open {c['title']}", "href": c["href"]} for c in cs[:3]] if cs else [{"label": "Today", "href": "#today"}])


def _other(ctx, _):
    return ("I can only answer from this client's figures: what is in question, what can be claimed, what needs you, "
            "a supplier's case, missing bills and the due date.", [])


def _brief(ctx, _):
    # Reuse guarded deterministic writers; no separate calculation or new claim.
    parts = [_needs_me(ctx, None), _open_total(ctx, None), _claim(ctx, None), _due(ctx, None)]
    links = {link["href"]: link for _, refs in parts for link in refs}
    return "\n\n".join(text for text, _ in parts), list(links.values())


WRITE = {"brief": _brief, "open_total": _open_total, "claim": _claim, "needs_me": _needs_me, "case": _case_answer,
         "missing": _missing, "due": _due, "act": _act, "other": _other}


def context(period: str, today: date, cases: list[dict], claim: tuple[Decimal, int], missing: list[dict],
            due: tuple[str, date] | None, at_stake_parts: dict | None = None) -> dict:
    """What answers may use. `cases`: case_id, title, supplier, invoice_no, status, reason, href, and stake as
    (label, Decimal) or None. `at_stake_parts`: `credit.breakdown(...)["at_stake_parts"]`, what the total is made of."""
    rows = [{**c, "reason": re.sub(r" \(\+?\d[\d ]+\)", "", c["reason"]), "stake_label": c["stake"][0] if c["stake"] else None,
             "stake": c["stake"][1] if c["stake"] else None} for c in cases]
    return {"period": period, "today": today, "cases": rows, "claim_tax": claim[0], "claim_bills": claim[1],
            "at_stake": sum((c["stake"] for c in rows if c["stake"] is not None), Decimal("0")),
            "parts": at_stake_parts, "missing": missing, "due": due}
