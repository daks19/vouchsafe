from decimal import Decimal

from gstagent.guard import check


def test_allows_only_computed_numbers():
    facts = [Decimal("4320.00"), "2026-11-30", "SGT/1023"]
    assert check("₹4,320 of ITC is at risk on SGT/1023; claim by 2026-11-30.", facts).ok


def test_blocks_invented_number():
    r = check("You will save ₹18,000 this month.", [Decimal("4320")])
    assert not r.ok and r.unknown == ("18000",)


def test_indian_grouping_is_understood():
    assert check("Penalty ₹1,00,000", [Decimal("100000")]).ok


FACTS = ["Chamundi Packaging", "CP/7781", "2026-10-01", Decimal("73160")]


def test_a_figure_glued_to_letters_is_still_seen():
    for text in ("Pay Rs.83160 now", "Pay Rs83160", "INR83160", "ரூ.83160 செலுத்தவும்"):
        assert not check(text, FACTS).ok, text
    assert check("invoice CP/7781 for Rs.73,160", FACTS).ok


def test_a_scale_word_the_facts_dont_use_is_blocked():
    # the 1 is allowed (it is in the date), but "₹1 lakh" is a figure nobody computed
    for text in ("Pay ₹1 lakh", "₹10 thousand", "₹1 करोड़", "₹10 ஆயிரம்", "₹73k"):
        assert not check(text, FACTS).ok, text
    assert check("Please replace the bill in your place", FACTS).ok  # "lac" inside a word is not a scale


def test_same_figures_catches_a_dropped_added_or_repeated_figure():
    from gstagent.guard import same_figures
    en = "CP/7781 dated 01-10-2026 for ₹73,160"
    assert same_figures(en, "दिनांक 01-10-2026 CP/7781 ₹73,160")          # reordered is fine
    assert not same_figures(en, "CP/7781 dated 01-10-2026")                  # amount dropped
    assert not same_figures(en, en + " (₹73,160)")                           # repeated
    assert not same_figures(en, en + " ₹5 lakh")                             # scale word added


def test_a_name_that_starts_like_lakh_is_not_a_figure():
    # Lakshmi and "target" (lakshya) in scripts where they begin with the same letters as the word for lakh
    for name in ("ಲಕ್ಷ್ಮಿ ಟ್ರೇಡರ್ಸ್", "లక్ష్మి ట్రేడర్స్", "লক্ষ্মী ট্রেডার্স", "ଲକ୍ଷ୍ମୀ", "லட்சுமி டிரேடர்ஸ்", "ಲಕ್ಷ್ಯ", "லட்சியம்"):
        assert check(name, []).ok, name
    # the amount words are still caught, alone or joined to what follows
    for spelled in ("ಒಂದು ಲಕ್ಷ ರೂಪಾಯಿ", "ಲಕ್ಷಗಟ್ಟಲೆ", "రెండు లక్షలు", "এক লক্ষ টাকা", "ஒரு லட்சம்", "லட்சக்கணக்கில்"):
        assert not check(spelled, []).ok, spelled
