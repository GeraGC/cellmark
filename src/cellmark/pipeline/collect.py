"""Read the grader's payload from each executed notebook into results/<id>.json."""
import json
import os

from ..graderlib.runtime import MIME
from ..i18n import flag_code
from ..notebook import Sections, is_grader_cell, read_nb
from .justify import Justify

STATUSES = {"evaluated", "blank", "undefined", "manual"}


def validate_payload(p):
    """Problems with a grader payload (empty list if fine). The full schema is schema/grader-payload.schema.json."""
    probs = []
    if not isinstance(p, dict):
        return ["payload is not an object"]
    for k in ("student_id", "parts", "flags"):
        if k not in p:
            probs.append(f"missing {k!r}")
    for part, pd in (p.get("parts") or {}).items():
        for sub, r in (pd.get("subparts") or {}).items():
            if r.get("status") not in STATUSES:
                probs.append(f"{part}.{sub}: bad status {r.get('status')!r}")
            s = r.get("score")
            if not isinstance(s, (int, float)) or not 0 <= s <= 1:
                probs.append(f"{part}.{sub}: score must be a number in [0, 1], got {s!r}")
            if not isinstance(r.get("flags", []), list) or not isinstance(r.get("notes", []), list):
                probs.append(f"{part}.{sub}: flags and notes must be lists")
    return probs


def n_cell_errors(nb):
    errs = timeouts = 0
    for c in nb.cells:
        if c.cell_type != "code" or is_grader_cell(c):
            continue
        for o in c.get("outputs", []):
            if o.get("output_type") == "error":
                errs += 1
                if o.get("ename") in ("KeyboardInterrupt", "CellTimeoutError"):
                    timeouts += 1
    return errs, timeouts


def collect(cfg, paths, only=None, log=print):
    sections = Sections(cfg)
    justify = Justify.from_config(cfg, sections)
    os.makedirs(paths.results, exist_ok=True)
    n = 0
    for fn in sorted(os.listdir(paths.executed)):
        if not fn.endswith(".ipynb"):
            continue
        sid = fn[:-6]
        if only and sid not in only:
            continue
        nb = read_nb(os.path.join(paths.executed, fn))
        meta = nb.metadata.get("cellmark", {})
        payload, grader_error = None, None
        for c in nb.cells:
            if c.cell_type == "code" and is_grader_cell(c):
                for o in c.get("outputs", []):
                    if MIME in o.get("data", {}):
                        payload = o["data"][MIME]
                    elif o.get("output_type") == "error":
                        grader_error = f"{o.get('ename')}: {o.get('evalue')}"
        flags = []
        if payload is not None:
            probs = validate_payload(payload)
            if probs:
                grader_error = "invalid grader payload: " + "; ".join(probs[:5])
                payload = None
        if payload is None:
            why = grader_error or meta.get("run_error") or ("not executed" if not meta.get("executed") else "?")
            payload = {"cellmark": 1, "student_id": sid, "params": {}, "names": {}, "parts": {}, "flags": []}
            flags.append({"code": "NO_OUTPUT", "message": why})
        res = dict(payload)
        res["flags"] = [f if isinstance(f, dict) else {"code": flag_code(f), "message": str(f)}
                        for f in res.get("flags", [])] + flags
        if meta.get("run_error"):
            res["flags"].append({"code": "RUN_ERROR", "message": meta["run_error"]})
        res["source_file"] = meta.get("source_file")
        res["n_cell_errors"], res["n_timeouts"] = n_cell_errors(nb)
        res["unjustified"] = justify.unjustified_parts(nb)
        for part in res["unjustified"]:
            for rec in res.get("parts", {}).get(part, {}).get("subparts", {}).values():
                if rec.get("status") == "evaluated":
                    rec.setdefault("flags", []).append({"code": "NO_CODE", "message": "typed answer, no code"})
        with open(os.path.join(paths.results, f"{sid}.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, ensure_ascii=False)
        n += 1
    log(f"  collected {n} result(s) into {paths.results}")
