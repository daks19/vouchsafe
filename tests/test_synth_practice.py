"""The sample practice's generator: one client per spec, and the sample shop it started from unchanged."""

import json

from gstagent import data
from gstagent.synth import generate

SAMPLE_FILES = ["profile.json", "suppliers.json", "books.json", "gstr2b_102026.json",
                "gstr1a_event.json", "ewb.json", "expected_matches.json"]


def test_seed_7_still_writes_the_sample_shop(tmp_path):
    generate.write(tmp_path, seed=7)
    for name in SAMPLE_FILES:
        assert json.loads((tmp_path / name).read_text()) == data.load_json(name), name
