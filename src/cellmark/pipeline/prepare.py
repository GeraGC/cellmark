"""Copy each submission to the executed/ folder with the grader cell appended."""
import hashlib
import json
import os
import re

import nbformat

from .. import graderlib
from ..i18n import catalogue
from ..notebook import TAG_GRADER, TAG_RAISES, add_tag, hide_source, is_grader_cell, read_nb, write_nb


def grader_settings(cfg):
    st = cfg["students"]
    return {"id_var": st["id_var"], "name_vars": list((st.get("name_vars") or {}).values()),
            "language": cfg["language"], "messages": catalogue(cfg["language"]).get("grader", {})}


def grader_fingerprint(cfg, grader_src):
    """Changes when anything that affects the injected cell changes: then notebooks are prepared again."""
    h = hashlib.sha256()
    for name, src in graderlib.sources(cfg.grader_libs, os.path.basename(cfg.grader_path), grader_src):
        h.update(name.encode() + b"\0" + src.encode() + b"\0")
    h.update(json.dumps(grader_settings(cfg), sort_keys=True).encode())
    h.update(json.dumps(cfg["kernel"], sort_keys=True).encode())
    return h.hexdigest()[:16]


def submission_files(cfg, paths, only=None, log=print):
    """[(student id, path)] of the normalised submissions <id>.ipynb."""
    id_rx = re.compile(cfg["students"]["id_pattern"])
    if not os.path.isdir(paths.submissions):
        raise SystemExit(f"submissions folder not found: {paths.submissions} (run `cellmark intake`, or use --dir)")
    out = []
    for fn in sorted(os.listdir(paths.submissions)):
        if not fn.endswith(".ipynb"):
            continue
        sid = fn[:-6]
        if not id_rx.fullmatch(sid):
            log(f"  [skip] not a student ID (students.id_pattern): {fn}")
            continue
        if not only or sid in only:
            out.append((sid, os.path.join(paths.submissions, fn)))
    return out


def prepare(cfg, paths, only=None, force=False, log=print):
    with open(cfg.grader_path, encoding="utf-8") as f:
        grader_src = f.read()
    compile(grader_src, cfg.grader_path, "exec")  # syntax errors now, not in every notebook
    fp = grader_fingerprint(cfg, grader_src)
    settings = grader_settings(cfg)
    gname = os.path.basename(cfg.grader_path)
    os.makedirs(paths.executed, exist_ok=True)
    n = 0
    for sid, src in submission_files(cfg, paths, only, log):
        dst = os.path.join(paths.executed, f"{sid}.ipynb")
        if os.path.exists(dst) and not force and os.path.getmtime(dst) >= os.path.getmtime(src):
            try:
                if read_nb(dst).metadata.get("cellmark", {}).get("grader") == fp:
                    continue
            except Exception:  # noqa: BLE001 -- unreadable: prepare again
                pass
        try:
            nb = read_nb(src)
        except Exception as e:  # noqa: BLE001
            log(f"  [ERROR] cannot read {os.path.basename(src)}: {e}")
            continue
        nb.cells = [c for c in nb.cells if not is_grader_cell(c)]
        for c in nb.cells:
            if c.cell_type == "code":
                add_tag(c, TAG_RAISES)
        code = nbformat.v4.new_code_cell(graderlib.grader_cell_source(cfg.grader_libs, gname, grader_src, sid,
                                                                      settings))
        add_tag(code, TAG_GRADER)
        add_tag(code, TAG_RAISES)
        hide_source(code)
        nb.cells.append(code)
        nb.metadata["kernelspec"] = dict(cfg["kernel"])
        nb.metadata["cellmark"] = {"student_id": sid, "source_file": os.path.basename(src), "grader": fp,
                                   "executed": False}
        write_nb(nb, dst)
        n += 1
    log(f"  prepared {n} notebook(s) in {paths.executed}")
