"""The docs stay in step with the code: every public library name is documented, and links resolve."""
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "src", "cellmark", "graderlib")
DOCS = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(ROOT, "docs")) for f in fs if f.endswith(".md")]
DOCS += [os.path.join(ROOT, f) for f in ("README.md", "AGENTS.md")]


def public_names(module):
    with open(os.path.join(LIB, module + ".py"), encoding="utf-8") as f:
        src = f.read()
    names = re.findall(r"^(?:def|class) ([A-Za-z][A-Za-z0-9_]*)", src, re.M)
    names += re.findall(r"^([A-Z][A-Z_]+) ?=", src, re.M)
    return names


@pytest.mark.parametrize("module", ["runtime", "checks_py", "checks_numpy", "checks_sage"])
def test_every_public_name_is_in_the_reference(module):
    with open(os.path.join(ROOT, "docs", "checks-reference.md"), encoding="utf-8") as f:
        ref = f.read()
    missing = [n for n in public_names(module) if not re.search(r"`%s[(`]" % re.escape(n), ref)]
    assert not missing, f"{module}: not in docs/checks-reference.md: {missing}"


def test_relative_links_resolve():
    bad = []
    for path in DOCS:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                continue
            file = target.split("#")[0]
            if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(path), file))):
                bad.append(f"{os.path.relpath(path, ROOT)}: {target}")
    assert not bad, bad
