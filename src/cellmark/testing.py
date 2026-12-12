"""`cellmark test` and `cellmark try`: check a grader before the real submissions arrive.

test: the solutions notebook must get full marks with no flags, the blank template must come out blank,
      and every notebook in the test submissions folder must match tests/expected.json.
try:  grade one notebook and print what the grader saw, subpart by subpart.

expected.json:
    {"<id>": {"about": "what this notebook exercises",
              "subparts": {"1a.rank": {"score": 1, "status": "correct", "flags": ["FORMAT_ALT"]}},
              "others": {"score": 1, "flags": []},
              "flags": ["ID_MISMATCH"],
              "total": 8.5}}
- score: the automatic mark as a fraction of the subpart's maximum, after carry-forward.
- status: the automatic status (correct, partial, own, wrong, blank, undefined, pending...), or a list of them.
- flags: the exact set of flag codes (omit to not check them).
- others: what every subpart not listed in "subparts" must satisfy (manual subparts are skipped).
- flags (student level) and total: checked when given.
"""
import filecmp
import json
import os
import re
import shutil
import tempfile

from .config import Paths
from .export.tables import compute
from .i18n import flag_code
from .intake import notebook_vars
from .pipeline.collect import collect
from .pipeline.prepare import prepare
from .pipeline.run import run

TOL = 1e-6


def _quiet(*a, **k):
    pass


def _sync(src, dst):
    """Copy only if the content differs, so unchanged notebooks are not run again."""
    if os.path.exists(dst) and filecmp.cmp(src, dst, shallow=False):
        return
    shutil.copy2(src, dst)


def _id_of(cfg, path, fallback):
    sid = notebook_vars(path, [cfg["students"]["id_var"]]).get(cfg["students"]["id_var"]) or fallback
    if not sid or not re.fullmatch(cfg["students"]["id_pattern"], sid):
        raise SystemExit(f"{os.path.basename(path)}: no valid student ID ({cfg['students']['id_var']} in the "
                         f"notebook is {sid!r}); set it, or give one (config test.*_id, or --id)")
    return sid


def _pipeline(cfg, paths, log, force=False):
    prepare(cfg, paths, force=force, log=log)
    run(cfg, paths, force=force, log=log)
    collect(cfg, paths, log=log)
    return {res["student_id"]: (res, parts, total, prov) for res, parts, total, prov in compute(cfg, paths, log=log)}


def _codes(flags):
    return sorted({flag_code(f) for f in flags})


def _compare_sub(s, exp):
    """Differences between one marked subpart and its expectation."""
    diffs = []
    frac = s["auto_earned"] / s["points"] if s["points"] else 0.0
    if "score" in exp and abs(frac - float(exp["score"])) > TOL:
        diffs.append(f"score {frac:.4g} (expected {exp['score']})")
    if "status" in exp:
        want = exp["status"] if isinstance(exp["status"], list) else [exp["status"]]
        if s["auto_status"] not in want:
            diffs.append(f"status {s['auto_status']} (expected {'/'.join(want)})")
    if "flags" in exp and _codes(s["flags"]) != sorted(set(exp["flags"])):
        diffs.append(f"flags {_codes(s['flags'])} (expected {sorted(set(exp['flags']))})")
    return diffs


def compare(entry, exp):
    """List of differences between a student's marks and an expectation (empty: pass)."""
    res, parts, total, _ = entry
    diffs = []
    listed = exp.get("subparts", {})
    known = {s["key"] for p in parts for s in p["subs"]}
    for k in listed:
        if k not in known:
            diffs.append(f"{k}: not a subpart in the config")
    for p in parts:
        for s in p["subs"]:
            if s["key"] in listed:
                e = listed[s["key"]]
            elif "others" in exp and s["auto_status"] != "pending":
                e = exp["others"]
            else:
                continue
            diffs += [f"{s['key']}: {d}" for d in _compare_sub(s, e)]
    if "flags" in exp and _codes(res.get("flags", [])) != sorted(set(exp["flags"])):
        diffs.append(f"student flags {_codes(res.get('flags', []))} (expected {sorted(set(exp['flags']))})")
    if "total" in exp and abs(total - float(exp["total"])) > 0.005:
        diffs.append(f"total {total:g} (expected {exp['total']})")
    return diffs


def describe(entry, log=print, only_keys=None):
    """Print a student's marks subpart by subpart: status, points, flags and notes."""
    res, parts, total, prov = entry
    for f in res.get("flags", []):
        log(f"    ! {flag_code(f)}: {f.get('message', '') if isinstance(f, dict) else f}")
    for p in parts:
        for s in p["subs"]:
            if only_keys is not None and s["key"] not in only_keys:
                continue
            rec = s["rec"]
            log(f"    {s['key']:<16} {s['auto_status']:<10} {s['auto_earned']:.3g}/{s['points']:.3g}"
                + "".join(f"  [{flag_code(f)}: {f.get('message', '')}]" for f in s["flags"]))
            if rec.get("student_repr") is not None and s["auto_status"] not in ("correct",):
                ans = rec["student_repr"] if len(rec["student_repr"]) <= 400 else rec["student_repr"][:400] + " ..."
                log("        answer: " + ans.replace("\n", "\n                "))
            for n in rec.get("notes", []):
                log(f"        note: {n}")
    log(f"    total {total:g} / {sum(p['points'] for p in parts):g}{' (provisional)' if prov else ''}")


def run_test(cfg, out=None, force=False, verbose=False, log=print):
    t = cfg["test"]
    out = os.path.abspath(out or os.path.join(cfg.root, "work", "test"))
    subdir = os.path.join(out, "submissions")
    os.makedirs(subdir, exist_ok=True)
    paths = Paths(cfg, out=out, submissions=subdir)
    paths.ensure()
    expected = {}
    wanted = set()
    sol = cfg.input_path(t.get("solutions"))
    sol_id = blank_id = None
    if sol and os.path.exists(sol):
        sol_id = _id_of(cfg, sol, t.get("solutions_id"))
        _sync(sol, os.path.join(subdir, f"{sol_id}.ipynb"))
        wanted.add(sol_id)
    else:
        log(f"  [warn] no solutions notebook ({t.get('solutions')}): skipped")
    if t.get("blank_id"):
        blank_id = t["blank_id"]
        _sync(cfg.template_path, os.path.join(subdir, f"{blank_id}.ipynb"))
        wanted.add(blank_id)
    else:
        log("  [warn] test.blank_id not set: the blank template is not tested")
    tdir = cfg.input_path(t.get("submissions"))
    if tdir and os.path.isdir(tdir):
        for fn in sorted(os.listdir(tdir)):
            if fn.endswith(".ipynb"):
                _sync(os.path.join(tdir, fn), os.path.join(subdir, fn))
                wanted.add(fn[:-6])
    exp_path = cfg.input_path(t.get("expected"))
    if exp_path and os.path.exists(exp_path):
        with open(exp_path, encoding="utf-8") as f:
            expected = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    for fn in os.listdir(subdir):  # notebooks removed from the test set
        if fn.endswith(".ipynb") and fn[:-6] not in wanted:
            os.remove(os.path.join(subdir, fn))
            for d, ext in ((paths.executed, ".ipynb"), (paths.results, ".json")):
                p = os.path.join(d, fn[:-6] + ext)
                if os.path.exists(p):
                    os.remove(p)
    log(f"== running {len(wanted)} test notebook(s) in {out}")
    marks = _pipeline(cfg, paths, log if verbose else _quiet, force=force)
    checks = []
    if sol_id:
        checks.append((sol_id, "solutions", {"others": {"score": 1, "flags": []}, "flags": []}))
    if blank_id:
        checks.append((blank_id, "blank template", {"others": {"status": ["blank", "undefined"], "flags": []}}))
    for sid, exp in expected.items():
        checks.append((sid, exp.get("about", ""), exp))
    failed = 0
    log("== results")
    for sid, about, exp in checks:
        entry = marks.get(sid)
        if entry is None:
            log(f"  FAIL {sid} ({about}): no results (missing notebook, or skipped by students.id_pattern)")
            failed += 1
            continue
        diffs = compare(entry, exp)
        if diffs:
            failed += 1
            log(f"  FAIL {sid} ({about})")
            for d in diffs:
                log(f"       {d}")
            describe(entry, log, only_keys={d.split(':', 1)[0] for d in diffs})
        else:
            log(f"  ok   {sid} ({about})")
        if verbose and not diffs:
            describe(entry, log)
    untested = sorted(set(marks) - {c[0] for c in checks})
    if untested:
        log(f"  [note] no expectations for: {', '.join(untested)} (add them to {t.get('expected')})")
    log(f"== {len(checks) - failed} passed, {failed} failed")
    return 1 if failed else 0


def try_notebook(cfg, nb_path, sid=None, keep=False, log=print):
    nb_path = os.path.abspath(nb_path)
    stem = os.path.splitext(os.path.basename(nb_path))[0]
    if sid is None:
        typed = notebook_vars(nb_path, [cfg["students"]["id_var"]]).get(cfg["students"]["id_var"])
        sid = next((c for c in (typed, stem) if c and re.fullmatch(cfg["students"]["id_pattern"], c)), None)
    if sid is None:
        raise SystemExit(f"{os.path.basename(nb_path)}: no valid student ID in the notebook or the file name; "
                         "give one with --id")
    out = tempfile.mkdtemp(prefix="cellmark-try-")
    subdir = os.path.join(out, "submissions")
    os.makedirs(subdir)
    shutil.copy2(nb_path, os.path.join(subdir, f"{sid}.ipynb"))
    paths = Paths(cfg, out=out, submissions=subdir)
    paths.ensure()
    marks = _pipeline(cfg, paths, _quiet, force=True)
    entry = marks.get(sid)
    log(f"== {os.path.basename(nb_path)} graded as {sid}")
    if entry is None:
        log("  no results")
        return 1
    describe(entry, log)
    if keep:
        log(f"  executed notebook: {os.path.join(paths.executed, sid + '.ipynb')}")
    else:
        shutil.rmtree(out, ignore_errors=True)
    return 0
