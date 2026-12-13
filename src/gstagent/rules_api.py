"""The rule cards as a list the pages can build forms from, and one card evaluated with the given inputs."""

from __future__ import annotations

from datetime import date

from fastapi import HTTPException

from gstagent.agent.graph import RULES
from gstagent.rules.logic import as_date


def listing(today: date) -> list[dict]:
    """Each rule's card in force today (else its newest), with its examples: their inputs shape the form."""
    out = []
    for rule_id, versions in sorted(RULES.cards.items()):
        card = next((c for c in versions if c.covers(today)), versions[-1])
        out.append({"id": rule_id, "version": card.version, "title": card.title, "citations": card.citations,
                    "verify": card.verify_before_release,
                    "examples": [{"name": e.name, "as_of": e.as_of, "inputs": e.inputs} for e in card.examples]})
    return out


def evaluate(rule_id: str, on: date, inputs: dict) -> dict:
    if rule_id not in RULES.cards:
        raise HTTPException(404, f"No rule card {rule_id}.")
    try:
        # An edited example may still carry its old as-of date.
        selector = {"gst.rcm_rent": "received_on", "notice.reply_time": "issued_on",
                    "gst.time_bar": "check_date", "msme.payment_due": "check_date"}.get(rule_id)
        if selector and inputs.get(selector):
            on = as_date(inputs[selector])
        r = RULES.evaluate(rule_id, on, **inputs)
    except Exception as e:  # a missing or unreadable input is the caller's to fix
        raise HTTPException(422, f"Could not work this out from those inputs: {e}") from None
    return {"rule_id": r.rule_id, "version": r.version, "value": r.value, "explanation": r.explanation,
            "citations": r.citations, "verify": r.verify_before_release}
