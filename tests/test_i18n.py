import json
from importlib import resources

from cellmark.graderlib.runtime import MESSAGES
from cellmark.i18n import catalogue, flag_code


def test_catalogues_cover_the_same_keys():
    en = catalogue("en")
    for lang in ("ca",):
        raw = json.loads(resources.files("cellmark.i18n").joinpath(f"{lang}.json").read_text())
        for section in ("status", "flags", "report", "ui"):
            assert set(raw[section]) == set(en[section]), (lang, section)
        assert set(raw["grader"]) == set(MESSAGES), lang


def test_fallback_and_flag_code():
    assert catalogue("ca")["status"]["correct"] == "Correcte"
    assert flag_code({"code": "FORMAT"}) == "FORMAT" and flag_code("DELTA: x") == "DELTA"
