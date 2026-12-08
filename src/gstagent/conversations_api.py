"""Every message sent and reply heard, across cases, with who and in which language."""

from __future__ import annotations

from gstagent import language

SENT = ("shop.asked", "supplier.messaged")


def messages(views: dict[str, dict], people: dict[str, tuple[str, str]]) -> list[dict]:
    """`views`: case id -> view; `people`: case id -> (who, language code) of the person asked."""
    out = []
    for cid, v in views.items():
        who, lang = people[cid]
        for e in v["timeline"]:
            if e["kind"] in SENT or e["kind"] == "shop.replied":
                out.append({"at": e["at"], "case_id": cid, "person": who, "text": e["summary"],
                            "direction": "reply" if e["kind"] == "shop.replied" else "sent",
                            "language": language.LANGUAGES.get(lang, lang)})
    return sorted(out, key=lambda m: m["at"], reverse=True)
