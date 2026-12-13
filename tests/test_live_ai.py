"""Live AI on the fictional demo: recorded readings stay recorded, anything else may use the AI inside a budget,
and any failure falls back to the recorded path with a label saying so. Every AI call here is a fake."""

import datetime
import os

import pytest

from gstagent import live_ai, llm
from gstagent.agent import demo

Q = "Did this order arrive?"
SCRIPTED = demo.REPLIES["ta-IN"]
CALLS: list = []


def offline_classify(q, r):
    return "unclear" if r not in demo.SCRIPTED else demo.SCRIPTED[r]


def offline_translate(text, lang):
    if text == "recorded text":
        return "recorded translation"
    raise llm.LLMError("not recorded yet")


def make(budget=None, ai=None, client="c1", translate=None):
    CALLS.clear()

    def fake_classify(q, r):
        CALLS.append(r)
        if isinstance(ai, Exception):
            raise ai
        return ai or "arrived"

    def fake_translate(text, lang):
        CALLS.append(text)
        if isinstance(translate, Exception):
            raise translate
        return translate or "live translation"

    return live_ai.Live(budget or live_ai.Budget(daily=3, per_client=2), client, offline_classify, offline_translate,
                        live_classify=fake_classify, live_translate=fake_translate)


def test_scripted_reply_is_read_by_the_recorded_rules_and_spends_nothing():
    b = live_ai.Budget(daily=3, per_client=2)
    lv = make(b)
    assert lv.classify(Q, SCRIPTED) == "never_ordered"
    assert CALLS == [] and b.left() == 3 and lv.who == "recorded rules"


def test_other_text_goes_to_the_ai_and_the_label_names_it(monkeypatch):
    monkeypatch.setattr(llm, "LAST", "gemini test-model")
    lv = make()
    assert lv.classify(Q, "maal aa gaya bhai") == "arrived"
    assert CALLS == ["maal aa gaya bhai"] and lv.who == "gemini test-model"


@pytest.mark.parametrize("err, label", [(llm.Busy("slow"), "recorded rules (AI busy)"),
                                        (llm.NoCredentials("no key"), "recorded rules (AI busy)")])
def test_an_ai_error_falls_back_to_the_recorded_reading(err, label):
    lv = make(ai=err)
    assert lv.classify(Q, "maal aa gaya bhai") == "unclear" and lv.who == label


def test_a_slow_ai_gives_up_and_falls_back(monkeypatch):
    import time
    monkeypatch.setattr(live_ai, "TIMEOUT", 0.05)
    lv = make()
    lv.live_classify = lambda q, r: time.sleep(0.5) or "arrived"
    assert lv.classify(Q, "maal aa gaya bhai") == "unclear" and lv.who == "recorded rules (AI busy)"


def test_client_cap_then_daily_cap():
    b = live_ai.Budget(daily=3, per_client=2)
    one, two = make(b, client="one"), make(b, client="two")
    one.classify(Q, "x1"), one.classify(Q, "x2")
    assert one.classify(Q, "x3") == "unclear" and one.who == "recorded rules (AI limit reached)"
    two.classify(Q, "y1")  # the third and last of the day
    assert two.classify(Q, "y2") == "unclear" and two.who == "recorded rules (AI limit reached)"


def test_translation_prefers_a_recorded_one_then_ai_then_raises():
    lv = make()
    assert lv.translate("recorded text", "ta-IN") == "recorded translation" and CALLS == []
    assert lv.translate("something new", "ta-IN") == "live translation"
    busy = make(translate=llm.Busy("slow"))
    with pytest.raises(llm.LLMError):
        busy.translate("something new", "ta-IN")


def test_budget_resets_on_a_new_day(monkeypatch):
    day = [datetime.date(2026, 12, 13)]
    monkeypatch.setattr(live_ai, "today", lambda: day[0])
    b = live_ai.Budget(daily=1, per_client=5)
    assert b.take("c") and not b.take("c")
    day[0] = datetime.date(2026, 12, 14)
    assert b.take("c")


def test_enabled_needs_the_flag_and_a_key(monkeypatch):
    for k in ("LIVE_AI", "GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(llm, "load_dotenv", lambda *a, **k: None)
    assert not live_ai.enabled()
    monkeypatch.setenv("LIVE_AI", "1")
    assert not live_ai.enabled()
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    assert live_ai.enabled()


def test_a_paid_provider_never_counts_as_a_free_key(monkeypatch):
    monkeypatch.setattr(llm, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("LIVE_AI", "1")
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    assert not live_ai.enabled()


def test_keys_are_read_from_the_hosts_secret_file_too(tmp_path, monkeypatch):
    secret = tmp_path / ".env"
    secret.write_text("LIVE_AI=1\nGEMINI_API_KEY=abc # a comment\n")
    monkeypatch.setattr(llm, "SECRET_FILE", secret)
    monkeypatch.chdir(tmp_path / "..")  # no .env in the working folder
    for k in ("LIVE_AI", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    llm.load_dotenv()
    assert os.environ["LIVE_AI"] == "1" and os.environ["GEMINI_API_KEY"] == "abc"
