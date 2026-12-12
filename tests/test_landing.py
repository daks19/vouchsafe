"""The landing page's story must read with JavaScript off, and say the same thing as the page does with it on."""

import re
from pathlib import Path

from gstagent import language, practice
from gstagent.agent import demo

FRONT = Path(__file__).resolve().parents[1] / "frontend"


def story() -> str:
    page = (FRONT / "index.html").read_text(encoding="utf-8")
    return re.search(r"<noscript>(.*?)</noscript>", page, re.S).group(1)


STEP = re.compile(r"\{ id: '(\w+)', title: '([^']+)'")


def inr(value: str) -> str:
    """'64310.00' -> '₹64,310': the Indian grouping, no paise, as the page writes it."""
    whole = str(int(float(value)))
    head, tail = whole[:-3], whole[-3:]
    return "₹" + ",".join(filter(None, [head[:-4], head[-4:-2], head[-2:], tail]))


def first_paint() -> str:
    page = (FRONT / "index.html").read_text(encoding="utf-8")
    return page.split("<!-- first-paint:")[1].split("<!-- /first-paint -->")[0]


def tour() -> str:
    return (FRONT / "src" / "components" / "landing" / "Tour.jsx").read_text(encoding="utf-8")


def phases() -> str:
    return (FRONT / "src" / "components" / "landing" / "phases.js").read_text(encoding="utf-8")


def test_the_story_without_javascript_follows_three_bills_through_five_phases():
    html, src = story(), tour()
    steps = STEP.findall(phases())
    assert [i for i, _ in steps] == ["find", "ask", "approve", "answer", "file"]
    assert all(title in html for _, title in steps)
    en = next(s for s in practice.samples() if s["lang"] == "en-IN")
    for b in [en | {"amount": en["value"]}, *practice.bills()]:
        assert b["supplier"] in html and inr(b["amount"]) in html, b["supplier"]
        assert b.get("invoice_no") is None or b["invoice_no"] in html
    assert all(label in html for label in re.findall(r"label: '([^']+)'", src.split("const KINDS")[1].split("};")[0]))
    assert "CP/7781" not in html  # the old landing's invoice
    assert "fictional" in html and "simulated" in html


def test_the_story_without_javascript_shows_several_languages_and_names_them_all():
    flat = " ".join(story().split())
    shown = [s["lang"] for s in practice.samples() if s["lang"] != "en-IN" and " ".join(s["text"].split()) in flat]
    assert len(shown) >= 3, shown
    assert all(f'lang="{"or" if code == "od-IN" else code[:2]}"' in story() for code in language.LANGUAGES)


def test_the_first_paint_matches_the_landing_before_its_data():
    page, src = first_paint(), tour()
    w1 = src.split("W1: {")[1].split("},")[0]
    q, line = re.search(r"q: '([^']+)'", w1)[1], re.search(r"line: '([^']+)'", w1)[1]
    assert f">{q}</h1>" in page and line in page
    assert all(label in page for label in re.findall(r"label: '([^']+)'", src.split("const KINDS")[1].split("};")[0]))
    assert "Pick a bill to follow" in page and 'href="#find"' in page and "Watch it, step by step" in page
    kept = re.search(r"!/\^#\(([^)]+)\)\$/", (FRONT / "index.html").read_text(encoding="utf-8"))[1].split("|")
    assert sorted(kept) == sorted([i for i, _ in STEP.findall(phases())] + ["top", "film", "try", "proof"])


def test_no_page_shares_an_address_with_a_landing_step():
    paths = set(re.findall(r"path: '([^']+)'", (FRONT / "src" / "pages.js").read_text(encoding="utf-8")))
    assert paths and not paths & ({i for i, _ in STEP.findall(phases())} | {"top", "film", "try", "proof"})


def test_every_sample_language_offers_the_three_answers_and_the_offline_demo_reads_them():
    for s in practice.samples():
        assert set(s["replies"]) == {"arrived", "still_coming", "never_ordered"}, s["lang"]
        for answer, said in s["replies"].items():
            assert demo.offline_classify(s["text"], said) == answer, (s["lang"], answer)
            assert s["lang"] == "en-IN" or language.in_script(said, s["lang"]), (s["lang"], said)


def test_every_sample_message_carries_its_amount_as_the_page_writes_it():
    # the page marks this exact string, then swaps it to show that a changed amount is blocked
    for s in practice.samples():
        assert inr(s["value"]) in s["text"], (s["lang"], s["value"])
