"""The browser's marking (assets/review.js) must agree with marking.py: run it with Node on a built site."""
import json
import os
import shutil
import subprocess

import pytest

from cellmark.cli import main
from cellmark.review import store

NODE = shutil.which("node")


def node(script):
    return subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_round2_matches_python():
    from importlib import resources
    js = str(resources.files("cellmark.site").joinpath("assets", "review.js"))
    xs = [0.125, 0.375, 2.675, 1.005, 0.285, 4.88, 1/3, 2/3, 0.5 + 0.125, 7.135, 0.045, 0.625, 1.875, 3.125, 0.0,
          10.0, 0.005, 0.015, 9.995, 0.214285714 * 3, 0.1 + 0.2] + [k / 1000 for k in range(0, 10001, 7)]
    out = json.loads(node(f"const R=require({json.dumps(js)}); console.log(JSON.stringify("
                          f"{json.dumps(xs)}.map(R.round2)))"))
    assert out == [round(x, 2) for x in xs]


@pytest.mark.kernel
@pytest.mark.skipif(not NODE, reason="node not installed")
def test_remark_matches_python(numpy_example, monkeypatch):
    monkeypatch.chdir(numpy_example)
    review = store.empty("sample-numpy")
    review["students"] = {
        "100024": {"subparts": {"1a.rank": {"score": 0.375, "reviewed": True, "auto_score": 0.0},
                                "1b.consistent": {"score": None, "reviewed": True, "auto_score": 0.5},
                                "1d.general": {"score": 0.8, "reviewed": True}},
                   "comments": {"1a": {"text": "ok"}}},
        "100035": {"subparts": {"2d.D": {"score": 0.125, "reviewed": True, "auto_score": 1.0}}, "comments": {}}}
    os.makedirs("review", exist_ok=True)
    store.save("review/review.json", review, backup=False)
    assert main(["all", "--dir", "tests/submissions"]) == 0
    js = os.path.abspath("site/assets/review.js")
    out = json.loads(node(
        f"global.window=global; const R=require({json.dumps(js)}); const fs=require('fs');"
        "eval(fs.readFileSync('site/data/students.js','utf8')); eval(fs.readFileSync('site/data/review.js','utf8'));"
        "const C=window.CELLMARK; console.log(JSON.stringify(C.students.map(s => { const r=R.remark(s, C.review);"
        "return {id: r.id, total: r.total, prov: r.provisional,"
        "parts: r.parts.map(p => [p.earned, p.status, p.comment]),"
        "flags: r.parts.map(p => p.subs.map(b => b.flags.map(f => f.code).join(','))) }; })))"))
    from cellmark.config import Paths, load_config
    from cellmark.export.tables import compute
    cfg = load_config("config.json")
    py = {res["student_id"]: (parts, total, prov) for res, parts, total, prov in compute(cfg, Paths(cfg))}
    for s in out:
        parts, total, prov = py[s["id"]]
        assert s["total"] == total and s["prov"] == prov, s["id"]
        assert s["parts"] == [[p["earned"], p["status"], p["comment"]] for p in parts], s["id"]
        assert s["flags"] == [[",".join(f["code"] for f in b["flags"]) for b in p["subs"]] for p in parts], s["id"]
