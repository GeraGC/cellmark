"""Experimental Sagebrush links: the fragment format, which cells go in, and that the option is off by default."""
import base64
import json
import os
import zlib

import nbformat

from cellmark.config import load_config
from cellmark.notebook import Sections
from cellmark.site import render, sagebrush

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "python-numpy")


def test_encoding_matches_sagebrush_reference():
    cells = ["x = 1", {"md": "## Δ and $x^2$"}, "print(x^2)"]
    z = sagebrush.encode(cells)
    assert "=" not in z and "+" not in z and "/" not in z  # base64url, no padding
    # the reference encoder from Sagebrush's llms.txt
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    ref = base64.urlsafe_b64encode(c.compress(json.dumps(cells).encode()) + c.flush()).rstrip(b"=").decode()
    assert sagebrush.decode(ref) == sagebrush.decode(z) == cells
    assert sagebrush.link(cells, "sage").startswith("https://sagebrush.space/#m=sage&z=")
    assert sagebrush.link(cells, "python", "https://dev.sagebrush.space/#old").startswith("https://dev.sagebrush.space/#z=")


def _cells(cfg, part):
    nb = nbformat.read(cfg.input_path("exam_solutions.ipynb"), as_version=4)
    return sagebrush.cells_upto(render.review_copy(nb), Sections(cfg), part)


def test_cells_up_to_a_part():
    cfg = load_config(os.path.join(EXAMPLE, "config.json"))
    upto = _cells(cfg, "1b")
    code = "\n".join(c for c in upto if isinstance(c, str))
    assert 'STUDENT_ID = "100008"' in code  # the header: params depend on it
    assert "e1a_" in code and "e1b_" in code and "e1c_" not in code
    assert any(isinstance(c, dict) and "Part (a)" in c["md"] for c in upto)
    assert not any(isinstance(c, str) and not c.strip() for c in upto)  # empty cells dropped
    everything = _cells(cfg, None)
    assert len(everything) > len(upto) and everything[:len(upto)] == upto
    assert _cells(cfg, "9z") is None


def test_names_are_removed_but_not_the_id():
    cfg = load_config(os.path.join(EXAMPLE, "config.json"))
    nb = render.review_copy(nbformat.read(cfg.input_path("exam_solutions.ipynb"), as_version=4))
    cfg["site"]["sagebrush"] = True
    url = sagebrush.links(cfg, nb, Sections(cfg), ["1a"])["parts"]["1a"]
    code = "\n".join(c for c in sagebrush.decode(url.split("z=", 1)[1]) if isinstance(c, str))
    assert '"Sample"' not in code and '"Solutions"' not in code
    assert 'NAME = ""  # removed by cellmark' in code and 'SURNAME = ""' in code
    assert 'STUDENT_ID = "100008"' in code
    redact = sagebrush._redactor(["NAME"])
    assert (redact("NAME == 'x'\n  NAME='Al'\nNAMES = 1")
            == "NAME == 'x'\n  NAME = \"\"  # removed by cellmark\nNAMES = 1")


def test_off_by_default_and_mode():
    cfg = load_config(os.path.join(EXAMPLE, "config.json"))
    nb = render.review_copy(nbformat.read(cfg.input_path("exam_solutions.ipynb"), as_version=4))
    assert cfg["site"]["sagebrush"] is False
    assert sagebrush.links(cfg, nb, Sections(cfg), ["1a"]) is None
    cfg["site"]["sagebrush"] = True
    out = sagebrush.links(cfg, nb, Sections(cfg), ["1a", "2d"])
    assert set(out["parts"]) == {"1a", "2d"}
    assert out["all"].startswith("https://sagebrush.space/#z=")  # a Python exam: no m=sage
    cfg["kernel"]["language"] = "sage"
    assert sagebrush.links(cfg, nb, Sections(cfg), ["1a"])["parts"]["1a"].startswith("https://sagebrush.space/#m=sage&z=")
