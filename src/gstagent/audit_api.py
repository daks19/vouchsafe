"""Every case's history as one hash chain: changing, removing or reordering any event changes the fingerprint."""

from __future__ import annotations

import hashlib
import json

START = "0" * 64


def _hash(prev: str, event: dict) -> str:
    return hashlib.sha256((prev + json.dumps(event, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()


def chain(histories: dict[str, list[dict]]) -> dict:
    """`histories`: case id -> its events."""
    events = sorted(({**e, "case_id": c} for c, es in histories.items() for e in es),
                    key=lambda e: (e["at"], e["case_id"]))
    prev, out = START, []
    for e in events:
        h = _hash(prev, e)
        out.append({**e, "prev": prev, "hash": h})
        prev = h
    return {"events": out, "fingerprint": prev}


def verify(events: list[dict], fingerprint: str) -> dict:
    """Recompute a downloaded history; says at which event it stops agreeing."""
    prev = START
    for i, e in enumerate(events):
        body = {k: v for k, v in e.items() if k not in ("prev", "hash")}
        if e.get("prev") != prev or e.get("hash") != _hash(prev, body):
            return {"ok": False, "first_bad": i}
        prev = e["hash"]
    return {"ok": prev == fingerprint, "first_bad": None if prev == fingerprint else len(events)}
