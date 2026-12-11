"""Provider switch in llm.py: each adapter's request and reply shape, offline (httpx.post is faked)."""

import json

import httpx
import pytest

from gstagent import llm

IMAGE = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QUJD"}}
TEXT = {"type": "text", "text": "Read this bill."}
SCHEMA = {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"], "additionalProperties": False}


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no real .env leaks in
    for k in ("LLM_PROVIDER", "LLM_MODEL", "LYZR_AGENT_ID", "LYZR_USER_ID", *llm.KEYS.values()):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(llm, "_busy_until", {})  # no busy model carried over from another test
    return monkeypatch


def fake_post(reply, status=200):
    sent = []

    def post(url, headers, json, timeout):
        sent.append({"url": url, "headers": headers, "body": json})
        return httpx.Response(status, json=reply, request=httpx.Request("POST", url))
    return post, sent


def test_gemini_is_the_default_and_sends_image_and_schema(env):
    env.setenv("GEMINI_API_KEY", "g-key")
    post, sent = fake_post({"status": "completed", "steps": [
        {"type": "thought", "content": []},
        {"type": "model_output", "content": [{"type": "text", "text": '{"a": "x"}'}]}]})
    env.setattr(llm.httpx, "post", post)
    assert llm.ask_json([IMAGE, TEXT], SCHEMA) == '{"a": "x"}'
    s = sent[0]
    assert s["url"].endswith("/v1beta/interactions") and s["headers"] == {"x-goog-api-key": "g-key"}
    assert s["body"]["model"] == llm.GEMINI_MODELS[0] and s["body"]["store"] is False
    assert s["body"]["input"] == [{"type": "image", "data": "QUJD", "mime_type": "image/png"}, TEXT]
    assert s["body"]["response_format"]["schema"] == SCHEMA
    assert llm.LAST == f"gemini {llm.GEMINI_MODELS[0]}"  # shown on the dashboard


def test_gemini_falls_back_to_the_next_free_model_when_busy(env):
    env.setenv("GEMINI_API_KEY", "g")
    sent = []

    def post(url, headers, json, timeout):
        sent.append(json["model"])
        if len(sent) == 1:
            return httpx.Response(503, json={"error": {"message": "high demand"}}, request=httpx.Request("POST", url))
        return httpx.Response(200, request=httpx.Request("POST", url), json={"status": "completed", "steps": [
            {"type": "model_output", "content": [{"type": "text", "text": "{}"}]}]})
    env.setattr(llm.httpx, "post", post)
    assert llm.ask_json([TEXT], SCHEMA) == "{}" and sent == list(llm.GEMINI_MODELS[:2])


def test_slow_text_reply_hands_over_to_the_next_model_but_photos_get_time(env):
    env.setenv("GEMINI_API_KEY", "g")
    seen = []

    def post(url, headers, json, timeout):
        seen.append((json["model"], timeout))
        if len(seen) == 1:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(200, request=httpx.Request("POST", url), json={"status": "completed", "steps": [
            {"type": "model_output", "content": [{"type": "text", "text": "{}"}]}]})
    env.setattr(llm.httpx, "post", post)
    assert llm.ask_json([TEXT], SCHEMA) == "{}"
    assert seen == [(llm.GEMINI_MODELS[0], llm.TEXT_TIMEOUT), (llm.GEMINI_MODELS[1], llm.TEXT_TIMEOUT)]
    seen.clear()
    llm.ask_json([IMAGE, TEXT], SCHEMA)
    assert seen[-1][1] == llm.TIMEOUT


def test_groq_picks_the_vision_model_only_for_images(env):
    env.setenv("LLM_PROVIDER", "groq")
    env.setenv("GROQ_API_KEY", "q-key")
    post, sent = fake_post({"choices": [{"finish_reason": "stop", "message": {"content": '{"a": "y"}'}}]})
    env.setattr(llm.httpx, "post", post)
    assert llm.ask_json([IMAGE, TEXT], SCHEMA) == '{"a": "y"}'
    llm.ask_json([TEXT], SCHEMA)
    assert [s["body"]["model"] for s in sent] == [llm.GROQ_VISION_MODEL, llm.GROQ_TEXT_MODEL]
    assert llm.LAST == f"groq {llm.GROQ_TEXT_MODEL}"
    assert sent[0]["headers"] == {"Authorization": "Bearer q-key"}
    assert sent[0]["body"]["messages"][0]["content"][0]["image_url"]["url"] == "data:image/png;base64,QUJD"
    assert sent[0]["body"]["response_format"]["json_schema"] == {"name": "reply", "strict": True, "schema": SCHEMA}


def test_key_and_model_come_from_dotenv(env, tmp_path):
    (tmp_path / ".env").write_text('# my keys\nLLM_PROVIDER=groq   # free\nGROQ_API_KEY="from-file"\n'
                                   'GEMINI_API_KEY=\nLLM_MODEL=m1\n')
    post, sent = fake_post({"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]})
    env.setattr(llm.httpx, "post", post)
    llm.ask_json([TEXT], SCHEMA)
    assert sent[0]["headers"]["Authorization"] == "Bearer from-file" and sent[0]["body"]["model"] == "m1"


def test_missing_or_refused_key_is_no_credentials(env):
    with pytest.raises(llm.NoCredentials, match="GEMINI_API_KEY"):
        llm.ask_json([TEXT], SCHEMA)
    env.setenv("GEMINI_API_KEY", "bad")
    env.setattr(llm.httpx, "post", fake_post({"error": {}}, status=403)[0])
    with pytest.raises(llm.NoCredentials):
        llm.ask_json([TEXT], SCHEMA)


@pytest.mark.parametrize("reply,status", [
    ({"error": {"message": "quota"}}, 429),                           # free-tier rate limit
    ({"status": "incomplete", "steps": []}, 200),                     # did not finish
    ({"status": "completed", "steps": []}, 200),                      # no text
])
def test_gemini_failures_are_llm_errors(env, reply, status):
    env.setenv("GEMINI_API_KEY", "g")
    env.setattr(llm.httpx, "post", fake_post(reply, status)[0])
    with pytest.raises(llm.LLMError):
        llm.ask_json([TEXT], SCHEMA)


def test_network_failure_and_unknown_provider_are_llm_errors(env):
    env.setenv("GEMINI_API_KEY", "g")

    def down(*a, **k):
        raise httpx.ConnectError("no network")
    env.setattr(llm.httpx, "post", down)
    with pytest.raises(llm.LLMError, match="could not reach gemini"):
        llm.ask_json([TEXT], SCHEMA)
    env.setenv("LLM_PROVIDER", "openai")
    with pytest.raises(llm.LLMError, match="use one of"):
        llm.ask_json([TEXT], SCHEMA)


def test_bill_schema_fits_groq_strict_mode():
    from gstagent.extract import SCHEMA as BILL  # strict mode: every field required, no extra fields

    def strict(s):
        return s.get("type") != "object" or (s["additionalProperties"] is False
                                             and set(s["required"]) == set(s["properties"])
                                             and all(strict(v) for v in s["properties"].values()))
    assert strict(BILL) and json.dumps(BILL)


def test_busy_gemini_falls_back_to_groq_when_its_key_is_set(env):
    env.setenv("GEMINI_API_KEY", "g")
    env.setenv("GROQ_API_KEY", "q")
    env.setenv("LLM_MODEL", "gemini-3.6-flash")   # names a Gemini model; must not be sent to Groq
    sent = []

    def post(url, headers, json, timeout):
        sent.append((url.split("/")[2], json["model"]))
        req = httpx.Request("POST", url)
        if "googleapis" in url:
            return httpx.Response(429, json={"error": {"message": "quota"}}, request=req)
        return httpx.Response(200, request=req, json={"choices": [{"finish_reason": "stop",
                                                                   "message": {"content": '{"a": "z"}'}}]})
    env.setattr(llm.httpx, "post", post)
    assert llm.ask_json([TEXT], SCHEMA) == '{"a": "z"}'
    assert sent == [("generativelanguage.googleapis.com", "gemini-3.6-flash"),
                    ("api.groq.com", llm.GROQ_TEXT_MODEL)]


def test_without_a_groq_key_busy_gemini_is_still_an_error(env):
    env.setenv("GEMINI_API_KEY", "g")
    env.setattr(llm.httpx, "post", fake_post({"error": {}}, status=503)[0])
    with pytest.raises(llm.Busy):
        llm.ask_json([TEXT], SCHEMA)


def test_a_busy_gemini_model_is_skipped_for_a_while(env):
    env.setenv("GEMINI_API_KEY", "g")
    sent = []

    def post(url, headers, json, timeout):
        sent.append(json["model"])
        if json["model"] == llm.GEMINI_MODELS[0]:
            raise httpx.ReadTimeout("busy")
        return httpx.Response(200, request=httpx.Request("POST", url), json={"status": "completed", "steps": [
            {"type": "model_output", "content": [{"type": "text", "text": "{}"}]}]})
    env.setattr(llm.httpx, "post", post)
    llm.ask_json([TEXT], SCHEMA)
    llm.ask_json([TEXT], SCHEMA)  # the second call goes straight to the next model: no second wait
    assert sent == [llm.GEMINI_MODELS[0], llm.GEMINI_MODELS[1], llm.GEMINI_MODELS[1]]
    env.setattr(llm, "_busy_until", {m: float("inf") for m in llm.GEMINI_MODELS})
    sent.clear()
    llm.ask_json([TEXT], SCHEMA)  # all marked busy: try them all again rather than give up
    assert sent[0] == llm.GEMINI_MODELS[0]


def test_lyzr_sends_text_to_the_agent_and_takes_the_json_from_its_answer(env):
    env.setenv("LLM_PROVIDER", "lyzr")
    env.setenv("LYZR_API_KEY", "l-key")
    env.setenv("LYZR_AGENT_ID", "agent-1")
    post, sent = fake_post({"response": 'Sure:\n```json\n{"a": "x"}\n```'})
    env.setattr(llm.httpx, "post", post)
    assert llm.ask_json([TEXT], SCHEMA) == '{"a": "x"}'
    s = sent[0]
    assert s["url"] == llm.LYZR_URL and s["headers"] == {"x-api-key": "l-key"}
    assert s["body"]["agent_id"] == "agent-1" and s["body"]["message"].startswith("Read this bill.")
    assert json.dumps(SCHEMA) in s["body"]["message"]
    assert llm.LAST == "lyzr agent-1"


def test_lyzr_line_breaks_inside_the_json_are_kept(env):
    env.setenv("LLM_PROVIDER", "lyzr")
    env.setenv("LYZR_API_KEY", "l-key")
    env.setenv("LYZR_AGENT_ID", "agent-1")
    env.setattr(llm.httpx, "post", fake_post({"response": '{"a": "पहली पंक्ति\nदूसरी"}'})[0])  # a real newline, as Lyzr sends it
    assert json.loads(llm.ask_json([TEXT], SCHEMA)) == {"a": "पहली पंक्ति\nदूसरी"}


def test_lyzr_without_an_agent_or_json_is_an_error_and_photos_go_to_gemini(env):
    env.setenv("LLM_PROVIDER", "lyzr")
    env.setenv("LYZR_API_KEY", "l-key")
    with pytest.raises(llm.NoCredentials):
        llm.ask_json([TEXT], SCHEMA)
    env.setenv("LYZR_AGENT_ID", "agent-1")
    env.setattr(llm.httpx, "post", fake_post({"response": "I can't help with that"})[0])
    with pytest.raises(llm.LLMError):
        llm.ask_json([TEXT], SCHEMA)
    with pytest.raises(llm.NoCredentials):  # a bill photo needs a vision model: Gemini, here without a key
        llm.ask_json([IMAGE, TEXT], SCHEMA)


def test_real_data_never_falls_back_to_a_free_tier(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("PAID_LLM", "yes")
    used = []

    def busy(p, *a):
        used.append(p)
        raise llm.Busy("busy")
    monkeypatch.setattr(llm, "_call", busy)
    with pytest.raises(llm.Busy):
        llm.ask_json([{"type": "text", "text": "hi"}], {})
    assert used == ["gemini"]


def test_a_pdf_bill_goes_to_gemini_as_a_document_and_groq_refuses_it(monkeypatch):
    from gstagent import extract
    sent = {}
    monkeypatch.setattr(llm, "ask_json", lambda content, schema, effort="medium": sent.setdefault("c", content) and "{}")
    monkeypatch.setattr(extract, "ask_json", llm.ask_json)
    extract.call_claude(b"%PDF-1.4", "application/pdf")
    assert sent["c"][0]["type"] == "document" and sent["c"][0]["source"]["media_type"] == "application/pdf"
    posted = {}

    def fake_post(url, headers, body, timeout=0):
        posted.update(body)
        return {"status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": "{}"}]}]}
    monkeypatch.setattr(llm, "_post", fake_post)
    llm._gemini(sent["c"], {}, "k", "m")
    assert posted["input"][0] == {"type": "document", "data": sent["c"][0]["source"]["data"], "mime_type": "application/pdf"}
    with pytest.raises(llm.LLMError, match="PDF"):
        llm._groq(sent["c"], {}, "k")
