"""The owner's read-back before filing: what the CA is preparing for this period, in the owner's own words.

Built in Python from the matcher and the cases, so every figure is computed, never written by the model. The model
only translates it, and the translation must carry exactly the same numbers (none added, changed or dropped).
Nothing here files anything: the owner confirms on the dashboard, then the CA files (simulated).
"""

from __future__ import annotations

import hashlib
from datetime import date
from decimal import Decimal
from typing import Callable

from gstagent import guard, gstin, language
from gstagent.llm import LLMError
from gstagent.models import BookEntry, DocType, Match, MatchStatus, PortalRecord
from gstagent.rules.logic import rupees


def _state(outcome: str | None, default: str) -> str:
    """Who did what on the case, in a few words; `default` while nobody has decided yet."""
    o = (outcome or "").removesuffix(".").replace(" (SIMULATED)", "")
    for start, says in (("Closed by the CA", "closed by your CA"),  # its reason is free text: never repeated here
                        ("Marked Pending", "marked Pending in IMS until the goods arrive"),
                        ("Goods arrived", "goods arrived; it will be matched when the bill comes"),
                        ("Owner declined", "you chose not to send the message")):
        if o.startswith(start):
            return says
    return "your CA " + o.removeprefix("The CA ") if o.startswith("The CA ") else default


HEADS = ("igst", "cgst", "sgst")


def credit_notes(portal: dict[str, PortalRecord], cases: list[dict], ims: dict[str, dict] | None = None) -> list[dict]:
    """Every credit note in GSTR-2B and what it does to the claim, per tax head. While its W4 case (Vouchsafe's
    credit-note case) is open it waits. Otherwise it follows its IMS state (`ims`: key -> {"action", "itc_reduce"}):
    accepted reduces by the ITC the CA declared (all of it if none); no action is deemed accepted, so GSTR-2B nets it
    in full; Pending waits; rejected does nothing."""
    by_id = {c["case_id"]: c for c in cases}
    out = []
    for k, p in portal.items():
        if p.doc_type != DocType.CREDIT_NOTE or p.rev == "Y":
            continue
        c = by_id.get(f"W4:{k}")
        full = {h: getattr(p, h) for h in HEADS}
        saved = (ims or {}).get(k) or {}
        action = saved.get("action") or "NO_ACTION"
        if (c and not c.get("outcome")) or action == "PENDING":
            state, heads = "waiting", full
        elif action == "REJECTED":
            continue
        else:
            cut = saved.get("itc_reduce") if action == "ACCEPTED" else None
            state, heads = "reduced", {h: Decimal(cut[h]) for h in HEADS} if cut else full
        out.append({"key": k, "supplier": p.trdnm, "invoice_no": p.inum, "date": p.dt, "state": state, "heads": heads,
                    "gst": sum(heads.values(), Decimal("0")), "case_id": c and c["case_id"]})
    return out


def items(matches: list[Match], bills: dict[str, BookEntry], cases: list[dict]) -> tuple[list[BookEntry], list[dict]]:
    """The bills that match, and each case's line as data: `kind` (no_bill, not_reported, amount_differs, cancelled
    or later), its bills and GST. `cases`: each case's view plus its waiting state. The owner's view counts these too."""
    dup = {m.book_id for m in matches if m.status == MatchStatus.DUPLICATE_IN_BOOKS}
    exposed = {}  # W3 case -> bills of a cancelled supplier dated on or after the cancellation (photos included)
    for c in cases:
        f = c["facts"]
        if c["workflow"] == "W3" and c["snapshots"]:
            ids = {s["bill_id"] for s in c["snapshots"]}
            if f.get("effective_from"):
                ids |= {b.id for b in bills.values() if gstin.check(b.supplier_gstin_raw).gstin == f["ctin"]
                        and b.invoice_date >= date.fromisoformat(f["effective_from"])}
            exposed[c["case_id"]] = sorted(ids - dup)
    held = {i for ids in exposed.values() for i in ids}
    matched = {m.portal_key: m.book_id for m in matches if m.status == MatchStatus.MATCHED}
    # rejected in IMS by the CA: never claimed, even if its bill turns up afterwards
    rejected = {f"{c['facts']['ctin']}|{c['facts']['invoice_no']}" for c in cases
                if c["workflow"] == "W1" and (c["outcome"] or "").startswith("The CA rejected")}
    ok = [bills[m.book_id] for m in matches if m.status == MatchStatus.MATCHED and m.book_id not in held
          and m.portal_key not in rejected and bills[m.book_id].doc_type != DocType.CREDIT_NOTE]  # see credit_notes
    out = []
    for c in cases:
        f = c["facts"]
        if c["workflow"] == "W2" and c["case_id"].partition(":")[2] not in bills:
            continue  # a voided purchase keeps its case history but no longer counts in the register
        k = f"{f['ctin']}|{f['invoice_no']}" if c["workflow"] == "W1" else None
        if k in matched and k not in rejected:
            continue  # its bill came in later: counted with the bills that match, or with the cancelled supplier's
        if c["workflow"] == "W1":
            out.append({"kind": "no_bill", "case": c, "bills": 1, "amount": Decimal(f["value"]),  # invoice value
                        "has_bill": k in matched})  # the bill came later, but the CA had already rejected it
        elif c["workflow"] == "W2" and (c["outcome"] or "").startswith("Supplier fixed"):
            out.append({"kind": "later", "case": c, "bills": 1, "amount": Decimal(f["tax"])})
        elif c["workflow"] == "W2":
            out.append({"kind": "not_reported" if f["problem"] == "missing_in_2b" else "amount_differs", "case": c,
                        "bills": 1, "amount": Decimal(f["at_risk"])})
        elif c["workflow"] == "W3" and c["snapshots"]:
            ids = exposed[c["case_id"]]
            out.append({"kind": "cancelled", "case": c, "bills": len(ids), "ids": ids,
                        "amount": sum((bills[i].tax for i in ids), Decimal("0"))})
    return ok, out


def draft(period: str, matches: list[Match], bills: dict[str, BookEntry], cases: list[dict],
          skipped: list[dict] = (), portal: dict[str, PortalRecord] | None = None,
          ims: dict[str, dict] | None = None) -> tuple[str, list]:
    """English read-back and the facts its numbers come from. `cases`: each case's view plus its waiting state.
    `skipped`: bills missing from this GSTR-2B that nobody is chasing yet (not late yet, or another month's)."""
    ok, lines_of = items(matches, bills, cases)
    gst = sum((b.tax for b in ok), Decimal("0"))
    month = date(int(period[2:]), int(period[:2]), 1)
    facts: list = [len(ok), gst, month.year]
    lines = [f"Before your CA files anything for your {month:%B %Y} purchases, please check this.",
             f"{len(ok)} bills match what your suppliers filed, with GST of {rupees(gst)}. Your CA checks them "
             "before claiming."]
    later, held_lines = [], []
    for it in lines_of:
        f, out, amt = it["case"]["facts"], it["case"]["outcome"], it["amount"]
        if it["kind"] == "no_bill":
            why = "" if it["has_bill"] else "on the GST portal, but you have no bill. "
            held_lines.append(f"- {f['supplier']} invoice {f['invoice_no']}, {rupees(amt)}: {why}"
                              f"Not claimed; {_state(out, 'still being checked')}.")
            facts += [f["invoice_no"], amt]
        elif it["kind"] == "later":
            later.append(f"- {f['supplier']} invoice {f['invoice_no']}: GST {rupees(amt)}. The supplier "
                         "corrected it, so this credit comes in a later month.")
            facts += [f["invoice_no"], amt]
        elif it["kind"] in ("not_reported", "amount_differs"):
            held_lines.append(f"- {f['supplier']} invoice {f['invoice_no']}: " + (
                f"GST {rupees(amt)} not claimed for now; the supplier has not reported it" + (f"; {_state(out, '')}." if out else ".")
                if it["kind"] == "not_reported"
                else f"the supplier filed a different amount, so {rupees(amt)} of its GST is at risk; "
                     f"{_state(out, 'your CA decides what to claim')}."))
            facts += [f["invoice_no"], amt]
        else:
            held_lines.append(f"- {f['supplier']}: {it['bills']} bills, GST {rupees(amt)}. The supplier's "
                              f"registration was cancelled from an earlier date; {_state(out, 'your CA decides, using the evidence pack')}.")
            facts += [it["bills"], amt]
    dup = {m.book_id for m in matches if m.status == MatchStatus.DUPLICATE_IN_BOOKS}
    held = {i for it in lines_of if it["kind"] == "cancelled" for i in it["ids"]}
    waiting = {s["bill_id"] for s in skipped} & bills.keys() - dup - held  # not in this GSTR-2B, not chased yet
    waiting = {i for i in waiting if bills[i].invoice_date >= month}  # an earlier month's may already be claimed
    if waiting:
        tax = sum((bills[i].tax for i in waiting), Decimal("0"))
        held_lines.append(f"- {len(waiting)} other bill{'s' if len(waiting) > 1 else ''}, GST {rupees(tax)}: their "
                          "suppliers haven't reported them for this month, so they aren't claimed now. Your CA has the list.")
        facts += [len(waiting), tax]
    notes = credit_notes(portal or {}, cases, ims)
    if cut := [n for n in notes if n["state"] == "reduced" and n["gst"]]:
        lines += ["Taken off for credit notes from suppliers:", *(
            f"- {n['supplier']} credit note {n['invoice_no']}: GST {rupees(n['gst'])}." for n in cut)]
        net = gst - sum((n["gst"] for n in cut), Decimal("0"))
        lines.append(f"So the GST to claim on matched bills is {rupees(net)}.")
        facts += [x for n in cut for x in (n["invoice_no"], n["gst"])] + [net]
    for n in (n for n in notes if n["state"] == "waiting"):
        held_lines.append(f"- {n['supplier']} credit note {n['invoice_no']}: waiting for a decision; it may reduce "
                          f"your credit by GST {rupees(n['gst'])}.")
        facts += [n["invoice_no"], n["gst"]]
    if held_lines:
        lines += ["Not claimed for now:", *held_lines]
    if later:
        lines += ["Comes in a later month:", *later]
    lines.append("Nothing is filed until you say yes here and your CA files it (SIMULATED).")
    text = "\n".join(lines)
    g = guard.check(text, facts)
    if not g.ok:
        raise ValueError(f"number guard blocked the read-back: {g.unknown}")
    return text, facts


def in_language(text: str, lang: str, translate: Callable[[str, str], str]) -> dict:
    """The read-back in the owner's language, English beside it; the hash binds the owner's yes to this exact text."""
    out = {"text": text, "text_en": None, "lang": "en-IN", "note": None}
    if lang != "en-IN":
        name = language.LANGUAGES.get(lang, lang)
        try:
            t = translate(text, lang)
        except LLMError as e:
            out["note"] = f"Shown in English: no {name} version yet ({e})."
        else:
            if guard.same_figures(text, t):  # the same figures, each as often: none added, dropped or repeated
                out = {"text": t, "text_en": text, "lang": lang, "note": None}
            else:
                out["note"] = f"Shown in English: the {name} version did not carry the same numbers."
    out["sha256"] = hashlib.sha256(out["text"].encode()).hexdigest()
    return out
