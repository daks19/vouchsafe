"""Cost meter: what each AI and voice call used, and for which case. The counts are measured from each provider's
reply; rupees appear only when the team sets the prices (no price is guessed here):

    PRICE_INR_PER_M_INPUT=...     # ₹ per million input tokens, for the model in use
    PRICE_INR_PER_M_OUTPUT=...    # ₹ per million output tokens
    PRICE_INR_PER_10K_TTS_CHARS=...   # Sarvam text-to-speech
    PRICE_INR_PER_STT_MINUTE=...      # Sarvam speech-to-text

shortcut: kept in memory, so a restart starts the count again; save it with the cases if it is to be billed.
"""

from __future__ import annotations

import contextvars
import os
import threading
import time
from decimal import Decimal, InvalidOperation

CASE: contextvars.ContextVar[str | None] = contextvars.ContextVar("meter_case", default=None)
OPUS_BYTES_PER_SECOND = 2000  # a 16 kbps Opus voice note; the minutes from it are an estimate, and say so
_LOG: list[dict] = []
_LOCK = threading.Lock()


class on_case:
    """`with meter.on_case(case_id):` every call inside is counted for that case."""

    def __init__(self, case_id: str):
        self.case_id = case_id

    def __enter__(self):
        self.token = CASE.set(self.case_id)

    def __exit__(self, *exc):
        CASE.reset(self.token)


def record(kind: str, provider: str, model: str = "", input_tokens: int = 0, output_tokens: int = 0,
           chars: int = 0, audio_bytes: int = 0) -> None:
    with _LOCK:
        _LOG.append({"at": time.time(), "case": CASE.get() or "other", "kind": kind, "provider": provider,
                     "model": model, "input_tokens": int(input_tokens or 0), "output_tokens": int(output_tokens or 0),
                     "chars": chars, "audio_bytes": audio_bytes})


def _price(name: str) -> Decimal | None:
    try:
        return Decimal(os.environ[name])
    except (KeyError, InvalidOperation):
        return None


def prices() -> dict[str, Decimal | None]:
    return {k: _price(k) for k in ("PRICE_INR_PER_M_INPUT", "PRICE_INR_PER_M_OUTPUT", "PRICE_INR_PER_10K_TTS_CHARS",
                                   "PRICE_INR_PER_STT_MINUTE")}


def _total(rows: list[dict], p: dict) -> dict:
    t = {"calls": len(rows), "input_tokens": sum(r["input_tokens"] for r in rows),
         "output_tokens": sum(r["output_tokens"] for r in rows), "tts_chars": sum(r["chars"] for r in rows),
         "stt_minutes_est": round(sum(r["audio_bytes"] for r in rows) / OPUS_BYTES_PER_SECOND / 60, 2)}
    parts = [(t["input_tokens"], p["PRICE_INR_PER_M_INPUT"], Decimal(1_000_000)),
             (t["output_tokens"], p["PRICE_INR_PER_M_OUTPUT"], Decimal(1_000_000)),
             (t["tts_chars"], p["PRICE_INR_PER_10K_TTS_CHARS"], Decimal(10_000)),
             (Decimal(str(t["stt_minutes_est"])), p["PRICE_INR_PER_STT_MINUTE"], Decimal(1))]
    used = [(q, price, per) for q, price, per in parts if q]
    t["inr"] = (str(sum((Decimal(q) * price / per for q, price, per in used), Decimal(0)).quantize(Decimal("0.01")))
                if all(price is not None for _, price, _ in used) else None)  # None: a price for something used is unset
    return t


def summary(case_ids: list[str] | None = None) -> dict:
    """Per case and in all, for these cases (all recorded when None)."""
    with _LOCK:
        rows = list(_LOG)
    if case_ids is not None:
        rows = [r for r in rows if r["case"] in set(case_ids)]
    p = prices()
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["case"], []).append(r)
    total = _total(rows, p)
    n = len([c for c in by if c != "other"])
    return {"cases": {c: _total(rs, p) for c, rs in sorted(by.items())}, "total": total, "cases_counted": n,
            "per_case_inr": (str((Decimal(total["inr"]) / n).quantize(Decimal("0.01"))) if total["inr"] and n else None),
            "prices_set": {k: v is not None for k, v in p.items()}}


def reset() -> None:
    with _LOCK:
        _LOG.clear()
