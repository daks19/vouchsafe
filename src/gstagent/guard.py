"""Number guard: no figure reaches the owner, supplier or CA unless the case computed it.

Every LLM-drafted message passes through `check()` with the facts the rule engine
produced (amounts, dates, invoice numbers, citations). Any number in the text that
is not among those facts blocks the message, and so does a scale word ("lakh", "crore",
"हज़ार", ...) the facts don't use: "₹1 lakh" must not pass because a date has a 1 in it.
`same_figures()` checks that a translation carries exactly the figures of its English
draft: none dropped, none added, none repeated.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Iterable

# Every run of digits counts, even glued to letters ("Rs.83160", "INR83160"); IDs in the facts are split the same
# way, so their digits stay allowed.
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")

# Words that multiply a figure, in English and in each supported script. shortcut: number words spelled out in full
# ("eighty-three") are not listed; translations never see the figures (language.translate), so they can't spell them.
LATIN_SCALES = ("hundred", "thousand", "lakh", "lakhs", "lac", "lacs", "crore", "crores", "million", "billion",
                "hazaar", "hazar", "k")
INDIC_SCALES = (  # thousand, lakh and crore in each script; "hundred" is left out: too short, it sits inside other words
    "हज़ार", "हजार", "लाख", "करोड़", "करोड", "হাজার", "লাখ", "লক্ষ", "কোটি", "వెయ్యి", "వేలు", "లక్ష", "కోటి", "కోట్ల",
    "ஆயிரம்", "லட்சம்", "லட்ச", "கோடி", "હજાર", "લાખ", "કરોડ", "ಸಾವಿರ", "ಲಕ್ಷ", "ಕೋಟಿ", "ആയിരം", "ലക്ഷം", "കോടി",
    "ହଜାର", "ଲକ୍ଷ", "କୋଟି", "ਹਜ਼ਾਰ", "ਹਜਾਰ", "ਲੱਖ", "ਕਰੋੜ",
)
SCALE_WORDS = LATIN_SCALES + INDIC_SCALES
_SCALE = re.compile(r"(?<=\d)k\b|\b(?:" + "|".join(w for w in LATIN_SCALES if w != "k") + r")\b|"
                    + "(?:" + "|".join(sorted(INDIC_SCALES, key=len, reverse=True)) + ")"
                    # not when a joining sign follows: ಲಕ್ಷ್ಮಿ and லட்சுமி are Lakshmi, not "lakh"
                    + "(?![\u094d\u09cd\u0a4d\u0acd\u0b4d\u0bbf\u0bc1\u0bcd\u0c4d\u0ccd\u0d4d])", re.I)


def _numbers(text: str) -> list[Decimal]:
    out = []
    for tok in _NUM.findall(text):
        try:
            out.append(Decimal(tok.replace(",", "")).normalize())
        except InvalidOperation:
            continue
    return out


def _scales(text: str) -> set[str]:
    return {m.group().lower() for m in _SCALE.finditer(text)}


@dataclass(frozen=True)
class GuardResult:
    ok: bool
    unknown: tuple[str, ...]


def check(text: str, facts: Iterable[object]) -> GuardResult:
    allowed: set[Decimal] = set()
    scales: set[str] = set()
    for f in facts:
        allowed |= set(_numbers(str(f)))
        scales |= _scales(str(f))
        if isinstance(f, Decimal):
            allowed.add(f.normalize())
    unknown = sorted(f"{n:f}" for n in set(_numbers(text)) - allowed) + sorted(_scales(text) - scales)
    return GuardResult(ok=not unknown, unknown=tuple(unknown))


def same_figures(draft: str, translated: str) -> bool:
    """The translation has exactly the draft's figures, each as often, and no scale word the draft lacks."""
    return Counter(_numbers(draft)) == Counter(_numbers(translated)) and _scales(translated) <= _scales(draft)
