"""Experimental "Try in Sagebrush" links (config `site.sagebrush`, off by default).

Sagebrush (https://sagebrush.space) is a notebook that runs Python, and much of Sage, in the browser. A link
carries the cells in its fragment: `#m=sage&z=<base64url of the raw-deflated JSON list of cells>`, each cell a
string of code or {"md": "<Markdown>"}; Python is the default mode (no `m=`). The fragment is not sent to any
server, and nothing runs until the reviewer presses Run all. Sagebrush covers only part of Sage, so a cell that
fails there may well work in Jupyter: the links are for quick experiments, not for grading decisions.

Sagebrush keeps opened notebooks in the browser (and syncs them for signed-in users), so the student's name
variables are blanked in the links. The ID stays: the exam's data usually depends on it.
"""
import base64
import json
import re
import zlib

DEFAULT_URL = "https://sagebrush.space/"


def encode(cells):
    """The `z=` value for a list of cells."""
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    data = json.dumps(cells, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(c.compress(data) + c.flush()).rstrip(b"=").decode("ascii")


def decode(z):
    """Inverse of encode (used by the tests)."""
    raw = base64.urlsafe_b64decode(z + "=" * (-len(z) % 4))
    return json.loads(zlib.decompress(raw, -15).decode())


def link(cells, mode="python", base=DEFAULT_URL):
    frag = ("m=sage&" if mode == "sage" else "") + "z=" + encode(cells)
    return base.split("#")[0] + "#" + frag


def _redactor(names):
    names = [n for n in names if n]
    if not names:
        return lambda src: src
    rx = re.compile(r"^(\s*)(" + "|".join(re.escape(n) for n in names) + r")\s*=(?!=).*$", re.M)
    return lambda src: rx.sub(lambda m: f'{m.group(1)}{m.group(2)} = ""  # removed by cellmark', src)


def _cell(c, redact):
    if c.cell_type == "markdown":
        return {"md": c.source} if c.source.strip() else None
    if c.cell_type == "code":
        return redact(c.source) if c.source.strip() else None
    return None


def cells_upto(nb, sections, part=None, redact_vars=()):
    """The notebook's cells from the start to the end of `part` (all of them if part is None).

    Returns None if the notebook has no cell in that part. Pass a review copy (render.review_copy), so that the
    grader cell is gone and cells that ran out of time are commented out. Assignments to `redact_vars` (the
    student's name variables) are replaced by empty strings."""
    seq = list(sections.iter(nb))
    if part is not None:
        last = max((i for i, (sec, _) in enumerate(seq) if sec == part), default=None)
        if last is None:
            return None
        seq = seq[:last + 1]
    redact = _redactor(redact_vars)
    return [x for x in (_cell(c, redact) for _, c in seq) if x is not None]


def mode_for(cfg):
    return "sage" if (cfg["kernel"].get("language") == "sage" or "sage" in (cfg["grader"].get("libs") or [])) \
        else "python"


def links(cfg, nb, sections, parts):
    """{"all": url, "parts": {part: url}} for one student's review copy, or None if the option is off."""
    site = cfg.get("site") or {}
    if not site.get("sagebrush"):
        return None
    base, mode = site.get("sagebrush_url") or DEFAULT_URL, mode_for(cfg)
    names = list((cfg["students"].get("name_vars") or {}).values())
    out = {"all": link(cells_upto(nb, sections, None, names), mode, base), "parts": {}}
    for p in parts:
        cells = cells_upto(nb, sections, p, names)
        if cells:
            out["parts"][p] = link(cells, mode, base)
    return out
