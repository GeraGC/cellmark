"""Locale catalogues: status labels, flag descriptions and the grader's messages for students."""
import json
from importlib import resources


def catalogue(language="en"):
    """The catalogue for a language, with English for anything it lacks."""
    def load(lang):
        try:
            text = resources.files(__package__).joinpath(f"{lang}.json").read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        return json.loads(text)
    base = load("en")
    other = load(language) if language != "en" else None
    if language != "en" and other is None:
        raise ValueError(f"no locale catalogue for language {language!r}")
    for section, values in (other or {}).items():
        if isinstance(values, dict):
            base.setdefault(section, {}).update(values)
    return base


def flag_code(flag):
    """The code of a flag: {"code": ...} or a legacy "CODE: message" string."""
    if isinstance(flag, dict):
        return flag.get("code", "")
    return str(flag).split(":", 1)[0].strip()
