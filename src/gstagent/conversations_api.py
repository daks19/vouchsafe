"""Every message sent and reply heard, across cases, with who and in which language."""

from __future__ import annotations

from gstagent import language

SENT = ("shop.asked", "owner.messaged", "supplier.messaged")
REPLIED = ("shop.replied", "owner.replied", "supplier.replied")  # the owner answers on a credit note (W4)


def messages(views: dict[str, dict], people: dict[str, tuple[str, str]]) -> list[dict]:
    """`views`: case id -> view; `people`: case id -> (who, language code) of the person asked, for their replies."""
    out = []
    for cid, v in views.items():
        who, lang = people[cid]
        sent = iter(v.get("outbox", []))  # one outbox item per send event, in the same order
        for e in v["timeline"]:
            if e["kind"] in SENT:
                m = next(sent, None) or {"to": who, "lang": lang, "text": e["summary"]}
                if m.get("grouped"):
                    continue  # one message for several bills: listed once, under the bill it went out with
                out.append({"at": e["at"], "case_id": cid, "person": m["to"], "text": m["text"], "direction": "sent",
                            "lang": m["lang"], "language": language.LANGUAGES.get(m["lang"], m["lang"]),
                            "voice": bool(m.get("voice"))})
            elif e["kind"] in REPLIED:  # a supplier's reply is a note on its case
                out.append({"at": e["at"], "case_id": cid, "person": who, "text": e["summary"], "direction": "reply",
                            "lang": lang, "language": language.LANGUAGES.get(lang, lang),
                            "voice": e["summary"] in v.get("voice_replies", [])})
    return sorted(out, key=lambda m: m["at"], reverse=True)
