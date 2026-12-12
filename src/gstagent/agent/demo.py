"""Run W1, W2 and W3 end to end on the mock portal, approving each pause the way the owner would.

    uv run python -m gstagent.agent.demo                 # offline: in-process mock portal, scripted reply reading
    uv run python -m gstagent.agent.demo --lang ta-IN    # the shop speaks Tamil (any code in gstagent.language)
    uv run python -m gstagent.agent.demo --live          # the LLM translates and reads replies (key in .env, see llm.py)

Offline, messages are shown in English with a note; --live sends each one in the recipient's language.

Every portal call, message and reply here is SIMULATED; the data is fictional.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from gstagent import data, language
from gstagent.agent import cases, reply
from gstagent.agent.graph import RULES, Agent
from gstagent.language import LANGUAGES
from gstagent.llm import LLMError
from gstagent.matcher import reconcile
from gstagent.mock_gstn.app import app as mock_app

TODAY = date.fromisoformat(data.SCENARIO["today"])
PERIOD = data.SCENARIO["period"]
CANCELLED = tuple(data.SCENARIO["cancelled"] or ())  # sample: Chamundi Packaging cancelled from July, backdated
# "No, we never placed this order", as the person at the shop might reply. Demo text: have a native speaker check.
REPLIES = {
    "en-IN": "No, we never ordered this.",
    "hi-IN": "नहीं भैया, यह ऑर्डर हमने दिया ही नहीं था।",
    "bn-IN": "না দাদা, এই অর্ডারটা আমরা দিইনি।",
    "te-IN": "లేదు సార్, ఆ ఆర్డర్ మేము ఇవ్వనే లేదు.",
    "mr-IN": "नाही साहेब, ही ऑर्डर आम्ही दिलीच नव्हती.",
    "ta-IN": "இல்லை சார், அந்த ஆர்டரை நாங்கள் கொடுக்கவே இல்லை.",
    "gu-IN": "ના ભાઈ, આ ઓર્ડર અમે આપ્યો જ નથી.",
    "kn-IN": "ಇಲ್ಲ ಸಾರ್, ಆ ಆರ್ಡರ್ ನಾವು ಕೊಟ್ಟೇ ಇಲ್ಲ",
    "ml-IN": "ഇല്ല സാർ, ആ ഓർഡർ ഞങ്ങൾ കൊടുത്തിട്ടില്ല.",
    "od-IN": "ନା ଭାଇ, ଏହି ଅର୍ଡର ଆମେ ଦେଇନାହୁଁ।",
    "pa-IN": "ਨਹੀਂ ਜੀ, ਇਹ ਆਰਡਰ ਅਸੀਂ ਦਿੱਤਾ ਹੀ ਨਹੀਂ ਸੀ।",
}
# The other two answers, per language, for the landing page's "try a reply". Not yet checked by native speakers.
ARRIVED = {
    "en-IN": "Yes, it has arrived.", "hi-IN": "हाँ भैया, माल आ गया है।", "bn-IN": "হ্যাঁ দাদা, মাল এসে গেছে।",
    "te-IN": "అవును సార్, సరుకు వచ్చింది.", "mr-IN": "हो साहेब, माल आला आहे.", "ta-IN": "ஆமா சார், சரக்கு வந்துவிட்டது.",
    "gu-IN": "હા ભાઈ, માલ આવી ગયો છે.", "kn-IN": "ಹೌದು ಸಾರ್, ಮಾಲು ಬಂದಿದೆ.", "ml-IN": "അതെ സാർ, സാധനം എത്തി.",
    "od-IN": "ହଁ ଭାଇ, ମାଲ୍ ଆସିଗଲାଣି।", "pa-IN": "ਹਾਂ ਜੀ, ਮਾਲ ਆ ਗਿਆ ਹੈ।",
}
STILL_COMING = {
    "en-IN": "Not yet, it is still on the way.", "hi-IN": "अभी नहीं आया, रास्ते में है।", "bn-IN": "এখনও আসেনি, রাস্তায় আছে।",
    "te-IN": "ఇంకా రాలేదు, దారిలో ఉంది.", "mr-IN": "अजून आला नाही, वाटेत आहे.", "ta-IN": "இன்னும் வரவில்லை, வழியில் இருக்கிறது.",
    "gu-IN": "હજી આવ્યો નથી, રસ્તામાં છે.", "kn-IN": "ಇನ್ನೂ ಬಂದಿಲ್ಲ, ದಾರಿಯಲ್ಲಿದೆ.", "ml-IN": "ഇതുവരെ വന്നിട്ടില്ല, വഴിയിലാണ്.",
    "od-IN": "ଏପର୍ଯ୍ୟନ୍ତ ଆସିନାହିଁ, ବାଟରେ ଅଛି।", "pa-IN": "ਅਜੇ ਨਹੀਂ ਆਇਆ, ਰਸਤੇ ਵਿੱਚ ਹੈ।",
}
# offline stand-in for Claude reading the reply
SCRIPTED = {r: answer for answer, by_lang in (("never_ordered", REPLIES), ("arrived", ARRIVED),
                                              ("still_coming", STILL_COMING)) for r in by_lang.values()}
# Offline, a typed reply is read by the three answer words the question itself offers (English), checked in this
# order so "not yet arrived" is still coming. shortcut: English only; the live LLM reads any language.
OFFLINE_WORDS = (("not_known", ("don't know", "dont know", "not know", "no idea")),
                 ("discount", ("discount",)),
                 ("returned", ("returned", " back", "return")),
                 ("partly_arrived", ("part ", "partly", "half", "only some", "short")),
                 ("other_branch", ("branch", "other shop", "another shop")),
                 ("never_ordered", ("never", "not ordered", "didn't order", "did not order")),
                 ("still_coming", ("still", "not yet", "coming", "on the way")),
                 ("arrived", ("arrived", "received", "came", "got it")))


def offline_classify(question: str, reply: str) -> str:
    """What the reply means, without an LLM: a scripted demo sentence, or one of the answer words; else unclear."""
    if reply in SCRIPTED:
        return SCRIPTED[reply]
    r = reply.lower()
    return next((answer for answer, words in OFFLINE_WORDS if any(w in r for w in words)), "unclear")
DEMO_CHOICE = ("pending", "collect_proof", "closed")  # the CA's pick in a scripted run; never Reject
DEMO_REASON = "Demo: closed by the CA."
DEMO_WHY = "Demo: the CA's choice."  # a credit note's Pending needs a reason too


# English message -> recorded live translations (docs/native-check-texts.md); needs a native-speaker check
RECORDED = json.loads(Path(__file__).with_name("demo_translations.json").read_text(encoding="utf-8"))


def offline_translate(text: str, lang: str) -> str:
    if found := RECORDED.get(text, {}).get(lang):
        return found
    raise LLMError("offline run; --live sends it translated")


def day_passes(agent: Agent, portal: httpx.Client, case_id: str) -> dict:
    """W2 waits for the supplier: one day passes. A supplier with a filing waiting in the shop's simulation (its
    gstr1a_event.json) files GSTR-1A on the first day, even after a Check again; the portal says 404 for any other."""
    if case_id.startswith("W2:"):
        portal.post("/mock-gstn/events/supplier-files-gstr1a", json={"ctin": agent.view(case_id)["facts"]["ctin"]})
    return agent.answer(case_id, {"type": "day_passed"})


def drive(agent: Agent, portal: httpx.Client, case_id: str, shop_lang: str) -> dict:
    """Answer every pause until the case ends: approve each draft, send the reply, let days pass, decide as the CA."""
    v = agent.view(case_id)
    while v["waiting"]:
        w = v["waiting"]
        if w["type"] == "approval":
            v = agent.approve(case_id)
        elif w["type"] == "reply":
            v = agent.answer(case_id, REPLIES[shop_lang])
        elif w["type"] == "ca_decision":
            choice = next(c for c in DEMO_CHOICE if c in w["options"])
            v = agent.decide(case_id, choice, reason=DEMO_REASON if choice == "closed" else DEMO_WHY)
        else:
            v = day_passes(agent, portal, case_id)
    return v


def cases_for(portal: httpx.Client, shop_lang: str | None = None, shop: data.Shop = data.SAMPLE,
              skipped: list[dict] | None = None) -> list[dict]:
    """A shop's cases from a fresh portal (for the sample: 5 from reconciliation + the W3 cancellation), by id.
    Bills not chased yet (not late, or from another month) go into `skipped` with the reason."""
    shop_lang = shop_lang or shop.profile.preferred_language
    portal.post("/mock-gstn/reset")
    books = shop.books()
    records = data.portal_records_from_2b(shop.gstr2b())
    todo = cases.from_matches(reconcile(books, records, RULES, cases.period_start(shop.period)), books, records,
                              shop.period, shop_lang, shop, skipped=skipped)
    todo += cases.credit_notes(records, books, shop.period, shop, shop_lang)
    for ctin, since in shop.cancellations:
        portal.post("/mock-gstn/events/supplier-cancelled", json={"ctin": ctin, "effective_from": since})
        todo.append(cases.cancellation(ctin, shop.period))
    return sorted((c for c in todo if c["workflow"] in shop.scenario["workflows"]), key=lambda c: c["case_id"])


def run(agent: Agent, portal: httpx.Client, shop_lang: str | None = None) -> dict[str, dict]:
    """The whole scenario, from a fresh portal. Returns each case's final view."""
    shop_lang = shop_lang or data.load_profile().preferred_language
    out = {}
    for c in cases_for(portal, shop_lang):
        agent.open(c)
        out[c["case_id"]] = drive(agent, portal, c["case_id"], shop_lang)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", choices=sorted(LANGUAGES), help="the shop's language (default: the profile's)")
    ap.add_argument("--live", action="store_true", help="the LLM translates messages and reads the reply")
    a = ap.parse_args(argv)
    classify = reply.classify if a.live else offline_classify
    portal = TestClient(mock_app)
    agent = Agent(portal, classify=classify, today=TODAY, translate=language.translate if a.live else offline_translate)
    try:
        results = run(agent, portal, a.lang)
    except LLMError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print("[SIMULATED: mock GST portal, simulated WhatsApp channel, fictional data]")
    for cid, v in results.items():
        print(f"\n=== {cid}  ->  {v['outcome']}")
        for e in v["timeline"]:
            print(f"  {e['kind']:<18} {e['summary'].splitlines()[0][:110]}")
        for m in v["outbox"]:
            note = f"  ({m['note']})" if m.get("note") else ""
            print(f"  -> to {m['to']} [{LANGUAGES[m['lang']]}]{note}\n     {m['text'][:110]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
