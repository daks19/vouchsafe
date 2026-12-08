"""Languages: every message a person reads goes out in that person's language.

Codes follow Sarvam's (`hi-IN`, `od-IN`, ...) so the voice channel can use them as they are. Claude can
translate other languages too; this list is the set we support, test and demo.
"""

from __future__ import annotations

import json
import re

from gstagent import guard
from gstagent.llm import LLMError, ask_json

LANGUAGES = {
    "en-IN": "English", "hi-IN": "Hindi", "bn-IN": "Bengali", "te-IN": "Telugu", "mr-IN": "Marathi",
    "ta-IN": "Tamil", "gu-IN": "Gujarati", "kn-IN": "Kannada", "ml-IN": "Malayalam", "od-IN": "Odia",
    "pa-IN": "Punjabi",
}

# Usual language by GSTIN state code; a person's own choice (profile, supplier record) always wins.
STATE_LANGUAGE = {
    "02": "hi-IN", "03": "pa-IN", "04": "hi-IN", "05": "hi-IN", "06": "hi-IN", "07": "hi-IN", "08": "hi-IN",
    "09": "hi-IN", "10": "hi-IN", "19": "bn-IN", "20": "hi-IN", "21": "od-IN", "22": "hi-IN", "23": "hi-IN",
    "24": "gu-IN", "27": "mr-IN", "29": "kn-IN", "32": "ml-IN", "33": "ta-IN", "36": "te-IN", "37": "te-IN",
}

# Unicode block of each language's own script; a translation must be written in it.
SCRIPTS = {
    "hi-IN": (0x0900, 0x097F), "mr-IN": (0x0900, 0x097F), "bn-IN": (0x0980, 0x09FF), "pa-IN": (0x0A00, 0x0A7F),
    "gu-IN": (0x0A80, 0x0AFF), "od-IN": (0x0B00, 0x0B7F), "ta-IN": (0x0B80, 0x0BFF), "te-IN": (0x0C00, 0x0C7F),
    "kn-IN": (0x0C80, 0x0CFF), "ml-IN": (0x0D00, 0x0D7F),
}


def in_script(text: str, lang: str) -> bool:
    """Most non-Latin letters are in the language's own script (Latin trade words and IDs are fine)."""
    lo, hi = SCRIPTS[lang]
    letters = [c for c in text if c.isalpha() and ord(c) > 0x024F]
    return bool(letters) and sum(lo <= ord(c) <= hi for c in letters) >= 0.9 * len(letters)


_IDS = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z][A-Z0-9][0-9A-Z]\b|\b[A-Z]{5}\d{4}[A-Z]\b")  # GSTIN, PAN

SCHEMA = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"],
          "additionalProperties": False}


def mask_ids(text: str) -> tuple[str, dict[str, str]]:
    """Replace each GSTIN/PAN with a token, so no ID reaches the LLM (spec §4)."""
    ids: dict[str, str] = {}

    def sub(m: re.Match) -> str:
        token = next((t for t, v in ids.items() if v == m.group()), f"[[ID{len(ids) + 1}]]")
        ids[token] = m.group()
        return token
    return _IDS.sub(sub, text), ids


def unmask(text: str, ids: dict[str, str]) -> str:
    for token, value in ids.items():
        text = text.replace(token, value)
    return text


_TOKEN = re.compile(r"\[\[(?:ID|N)\d+\]\]")
_FIGURE = re.compile(r"(?:\[\[ID\d+\]\])|(\S*\d\S*)")


def mask_figures(text: str) -> tuple[str, dict[str, str]]:
    """Replace every word with a digit in it (amounts, dates, invoice numbers, form names) with [[N..]], so the
    translation never sees a figure and can't change, drop, swap or spell one out. ID tokens are left as they are."""
    figs: dict[str, str] = {}

    def sub(m: re.Match) -> str:
        word = m.group(1)
        if word is None:
            return m.group()
        lead = len(word) - len(word.lstrip("(\"'"))
        core = word[lead:]
        tail = ""
        while core and core[-1] in ".,;:!?\"')" and not core[-1].isdigit():
            if core[-1] == ")" and core.count("(") >= core.count(")"):
                break  # "16(4)" keeps its own bracket
            core, tail = core[:-1], core[-1] + tail
        if not any(c.isdigit() for c in core):
            return word
        token = f"[[N{len(figs) + 1}]]"
        figs[token] = core
        return word[:lead] + token + tail
    return _FIGURE.sub(sub, text), figs


def translate(text: str, lang: str) -> str:
    """English draft -> the recipient's language. Figures and IDs go out as tokens and come back in place, so the
    model never handles a number; anything that looks like a figure outside a token is refused."""
    if lang == "en-IN":
        return text
    masked, ids = mask_ids(text)
    masked, figs = mask_figures(masked)
    out = ask_json([{"type": "text", "text": (
        f"Translate this message into {LANGUAGES.get(lang, lang)}, written in the {LANGUAGES.get(lang, lang)} script "
        "(not Latin letters), for a small business in India. Use plain, polite, "
        "everyday words a shopkeeper would use; keep English trade words people say anyway (bill, invoice, GST). "
        "Every [[...]] token stands for an amount, date, invoice number, form name or ID: keep each token exactly as "
        "written, once, and never write a number or a number word of your own. Keep the line breaks.\n\n" + masked)}],
        SCHEMA, effort="low")
    try:
        result = json.loads(out)["text"]
    except (json.JSONDecodeError, KeyError) as e:
        raise LLMError(f"translation was not in the expected shape: {e}") from e
    if any(t not in result for t in ids):
        raise LLMError("translation dropped a GSTIN/PAN placeholder")
    if lang in SCRIPTS and not in_script(result, lang):
        raise LLMError(f"translation is not in the {LANGUAGES[lang]} script")
    if any(result.count(t) != 1 for t in figs):
        raise LLMError("translation dropped or repeated a figure")
    rest = _TOKEN.sub(" ", result)
    if any(c.isdigit() for c in rest) or guard._scales(rest):
        raise LLMError("translation wrote a figure of its own")
    return unmask(unmask(result, figs), ids)
