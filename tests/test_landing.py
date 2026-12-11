"""The landing page's story must read with JavaScript off, and say the same thing as the page does with it on."""

import re
from pathlib import Path

from gstagent import data, language
from gstagent.agent import cases, demo

FRONT = Path(__file__).resolve().parents[1] / "frontend"


def story() -> str:
    page = (FRONT / "index.html").read_text(encoding="utf-8")
    return re.search(r"<noscript>(.*?)</noscript>", page, re.S).group(1)


def test_the_story_without_javascript_shows_the_sample_invoice_and_its_three_places():
    html = story()
    landing = (FRONT / "src" / "components" / "landing" / "Landing.jsx").read_text(encoding="utf-8")
    titles = re.findall(r"""^  \[(?:'([^']+)'|"([^"]+)"),""", landing.split("const STAGES = [")[1].split("];")[0], re.M)
    assert len(titles) == 3 and all((a or b) in html for a, b in titles)
    case = next(c for c in demo.cases_for(demo.TestClient(demo.mock_app)) if c["case_id"].endswith("CP/7781"))
    f = case["facts"]
    assert f["supplier"] in html and f["invoice_no"] in html and "₹73,160" in html and "Did this order arrive?" in html
    assert "fictional" in html and "simulated" in html


def test_the_story_without_javascript_shows_several_languages_and_names_them_all():
    html = story()
    english = next(t for t in demo.RECORDED if t.startswith("Chamundi Packaging invoice CP/7781") and "arrive?" in t)
    shown = [lang for lang, text in demo.RECORDED[english].items() if text in html]
    assert len(shown) >= 3, shown
    assert all(f'lang="{"or" if code == "od-IN" else code[:2]}"' in html for code in language.LANGUAGES)


def test_every_sample_language_offers_the_three_answers_and_the_offline_demo_reads_them():
    from gstagent import practice
    for s in practice.samples():
        assert set(s["replies"]) == {"arrived", "still_coming", "never_ordered"}, s["lang"]
        for answer, said in s["replies"].items():
            assert demo.offline_classify(s["text"], said) == answer, (s["lang"], answer)
            assert s["lang"] == "en-IN" or language.in_script(said, s["lang"]), (s["lang"], said)


def test_every_sample_message_carries_its_amount_as_the_page_writes_it():
    # the page marks this exact string, then swaps it to show that a changed amount is blocked
    from gstagent import practice
    for s in practice.samples():
        whole = str(int(float(s["value"])))
        head, tail = whole[:-3], whole[-3:]
        grouped = ",".join(filter(None, [head[:-4], head[-4:-2], head[-2:], tail]))
        assert f"₹{grouped}" in s["text"], (s["lang"], grouped, s["value"])
