"""The sample practice: its clients start mid-month. Each case is moved as far as `practice.json` says, through the
workspace's own buttons (approve the text shown, the shop's reply, a day passing, the CA's decision), so its history
is the agent's own."""

from __future__ import annotations

from fastapi.testclient import TestClient

from gstagent.agent import demo

START = ("new", "asked", "with_ca", "resolved", "declined")
WORKFLOW = {"portal_only": "W1", "not_filed_will_file": "W2", "not_filed_silent": "W2", "amount_mismatch": "W2",
            "cancelled": "W3"}


def targets(spec: dict, case_ids: list[str]) -> dict[str, str]:
    """Case id -> how far it starts. A client's problems of one workflow pair up with its cases of that workflow in
    order: W2 by bill number (the generator numbers problem bills in spec order); W1 and W3 are alike within a
    workflow, so any fixed order does."""
    out = {}
    for wf in ("W1", "W2", "W3"):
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
                                                       "reason": demo.DEMO_REASON if choice == "closed" else ""})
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
