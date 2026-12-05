"""The cost meter counts what each AI and voice call used, per case; rupees only from prices the team sets."""

import json
from decimal import Decimal

from fastapi.testclient import TestClient

from gstagent import llm, meter
from gstagent.dashboard import make_app

W1 = "W1:29CHCFC7955B1Z0|CP/7781"


def test_a_gemini_call_is_counted_for_its_case(monkeypatch):
    meter.reset()
    monkeypatch.setattr(llm, "_post", lambda url, h, body, timeout=0: {
        "status": "completed", "usage": {"total_input_tokens": 1200, "total_output_tokens": 300, "total_thought_tokens": 50},
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": "{}"}]}]})
    with meter.on_case("0:W1:x"):
        llm._gemini([{"type": "text", "text": "hi"}], {}, "k", "m")
    llm._gemini([{"type": "text", "text": "hi"}], {}, "k", "m")      # no case: counted as other
    s = meter.summary()
    assert s["cases"]["0:W1:x"]["input_tokens"] == 1200 and s["cases"]["0:W1:x"]["output_tokens"] == 350
    assert s["total"]["calls"] == 2 and s["total"]["inr"] is None     # no prices set: no rupees guessed


def test_rupees_appear_only_when_every_used_price_is_set(monkeypatch):
    meter.reset()
    with meter.on_case("0:a"):
        meter.record("text", "claude", "m", 1_000_000, 100_000)
        meter.record("speech", "sarvam", "t", chars=5000)
    monkeypatch.setenv("PRICE_INR_PER_M_INPUT", "100")
    monkeypatch.setenv("PRICE_INR_PER_M_OUTPUT", "500")
    assert meter.summary()["total"]["inr"] is None                    # the voice price is missing
    monkeypatch.setenv("PRICE_INR_PER_10K_TTS_CHARS", "20")
    s = meter.summary()
    assert s["total"]["inr"] == "160.00" and s["per_case_inr"] == "160.00"   # 100 + 50 + 10


def test_the_workspace_shows_its_own_cases_costs_and_the_cafe_helpers_visits(monkeypatch):
    meter.reset()
    monkeypatch.setenv("CAFE_FEE_PER_VISIT_INR", "40")
    c = TestClient(make_app())
    run = c.get("/api/cases").json()["run"]
    sha = lambda: c.get(f"/api/cases/{W1}").json()["waiting"]["sha256"]  # noqa: E731
    c.post(f"/api/cases/{W1}/approve", json={"approve": True, "sha256": sha()})
    for _ in range(2):                                                 # two unclear answers: to the CA
        c.post(f"/api/cases/{W1}/reply", json={"text": "hmm", "run": run})
        if c.get(f"/api/cases/{W1}").json()["waiting"]["type"] == "approval":
            c.post(f"/api/cases/{W1}/approve", json={"approve": True, "sha256": sha()})
    c.post(f"/api/cases/{W1}/decide", json={"choice": "cafe_visit", "sha256": sha()})
    c.post(f"/api/cases/{W1}/approve", json={"approve": True, "sha256": sha()})
    c.post(f"/api/cases/{W1}/reply", json={"text": "still coming", "run": run})
    with meter.on_case(f"0:{W1}"):
        meter.record("text", "gemini", "m", 10, 5)
    with meter.on_case("7:W1:other-client"):
        meter.record("text", "gemini", "m", 999, 999)
    got = c.get("/api/costs").json()
    assert got["cafe"] == {"visits": 1, "answered": 1, "fee_per_visit": "40", "earned": "40"}
    assert got["meter"]["cases"][W1]["input_tokens"] == 10 and got["meter"]["total"]["input_tokens"] == 10


def test_a_cases_history_is_a_hash_chain_with_a_fingerprint():
    import hashlib
    c = TestClient(make_app())
    h = c.get(f"/api/cases/{W1}/history").json()
    prev = "0" * 64
    for e in h["events"]:
        body = {k: v for k, v in e.items() if k not in ("prev", "hash")}
        assert e["prev"] == prev
        prev = hashlib.sha256((prev + json.dumps(body, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()
        assert e["hash"] == prev
    assert h["fingerprint"] == prev and len(h["events"]) >= 1
