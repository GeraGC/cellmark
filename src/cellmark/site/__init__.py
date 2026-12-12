"""The site (site/): overview, student views, statistics and student reports, plus output/feedback.zip.

    site/index.html          overview of every student (teacher only: shows flags)
    site/student.html?id=X   one student: marks, flags, answers, highlighted code, the full notebook
    site/stats.html          statistics
    site/reports/            one report per student, without flags (also zipped in output/feedback.zip)
    site/notebooks/          review copies of the notebooks (with outputs) and the submitted files
    site/data/, site/assets/ what the pages load (works from disk, no server needed)

The site holds names, IDs, grades and code: share it only through something with access control.
"""
import hashlib
import json
import os
import re
import shutil
import urllib.parse
import zipfile
from datetime import datetime, timezone
from importlib import resources

from ..i18n import catalogue
from ..marking import student_name
from ..notebook import Sections, read_nb, write_nb
from ..review import store
from . import render, sagebrush
from .report import MATHJAX, render_report, report_filename
from .stats import build_stats, headline_tiles

MAX_REPR = 3000


def _safe(sid):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", sid)


def _js(name, value):
    return (f"window.CELLMARK = window.CELLMARK || {{}};\nCELLMARK.{name} = "
            + json.dumps(value, ensure_ascii=False) + ";\n")


def _head(title, cfg, extra=""):
    return (f"<!doctype html><html lang='{render.esc(cfg['language'])}'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><title>{render.esc(title)}</title>"
            f"<link rel='stylesheet' href='assets/cellmark.css'>{extra}</head>")


def _sub_data(s):
    rec = s["rec"]
    rep = rec.get("student_repr")
    if rep and len(rep) > MAX_REPR:
        rep = rep[:MAX_REPR] + " ... [truncated]"
    latex = rec.get("student_latex")
    if latex and len(latex) > MAX_REPR:
        latex = None
    return {"key": s["key"], "sub": s["sub"], "label": s["label"], "points": s["points"], "earned": s["earned"],
            "status": s["status"], "auto_earned": s["auto_earned"], "auto_status": s["auto_status"],
            "reviewed": s["reviewed"], "notes": rec.get("notes", []),
            "flags": [f for f in s["flags"] if f.get("code") != "AUTO_CHANGED"],  # the pages recompute it
            "student_latex": latex, "student_repr": rep, "key_latex": rec.get("key_latex"),
            "own_key_latex": rec.get("own_key_latex")}


def _jupyter_link(cfg, path):
    url = (cfg.get("site") or {}).get("jupyter_url")
    if not url:
        return None
    root = cfg.input_path((cfg.get("site") or {}).get("jupyter_root") or ".")
    rel = os.path.relpath(path, root)
    if rel.startswith(".."):
        return None
    return url.rstrip("/") + "/lab/tree/" + urllib.parse.quote(rel.replace(os.sep, "/"))


def _class_size(cfg):
    cl = cfg["class_list"]
    if not cl.get("file"):
        return None
    try:
        from ..intake.classlist import read_class_list
        return len(read_class_list(cfg.input_path(cl["file"]), cl["columns"]))
    except Exception:  # noqa: BLE001
        return None


def config_data(cfg):
    """What config.html edits: the file as written, the defaults, the schema (descriptions) and the kernels here."""
    from ..config import DEFAULTS
    from ..init import available_kernels
    with open(cfg.path, encoding="utf-8") as f:
        raw = json.load(f)
    schema = json.loads(resources.files("cellmark").joinpath("schema/config.schema.json").read_text(encoding="utf-8"))
    return {"raw": raw, "defaults": DEFAULTS, "schema": schema, "kernels": available_kernels()}


def build_site(cfg, paths, summary, log=print):
    cat = catalogue(cfg["language"])
    U = cat["ui"]
    flags_desc = dict(cat["flags"])
    flags_desc.update(cfg.get("flags") or {})
    sections = Sections(cfg)
    template = read_nb(cfg.template_path)
    statements = sections.statements(template)
    classify = render.LineClassifier(template, cfg["structure"]["answer_prefix"])
    site = paths.site
    dirs = {k: os.path.join(site, k) for k in ("assets", "data", "reports", "notebooks")}
    dirs["detail"] = os.path.join(dirs["data"], "s")
    for k in ("reports", "notebooks", "detail"):  # regenerated in full: nothing stale is left behind
        shutil.rmtree(dirs[k], ignore_errors=True)
    for d in dirs.values():
        os.makedirs(d, exist_ok=True)
    for name in ("cellmark.css", "app.js", "review.js", "grade.js", "configedit.js"):
        shutil.copyfile(str(resources.files(__package__).joinpath("assets", name)), os.path.join(dirs["assets"], name))
    # bundled MathJax: maths renders without a network connection
    shutil.copytree(str(resources.files(__package__).joinpath("assets", "mathjax")),
                    os.path.join(dirs["assets"], "mathjax"), dirs_exist_ok=True)

    students = []
    for res, parts, total, prov in summary:
        sid = res["student_id"]
        safe = _safe(sid)
        name = student_name(res)
        exe = os.path.join(paths.executed, f"{sid}.ipynb")
        nb = read_nb(exe) if os.path.exists(exe) else None
        secs = sections.by_section(nb) if nb is not None else {}
        rname = report_filename(res)
        with open(os.path.join(dirs["reports"], rname), "w", encoding="utf-8") as f:
            f.write(render_report(cfg, cat, res, parts, total, prov, statements, secs, classify, name))
        rcopy = render.review_copy(nb) if nb is not None else None
        detail = {"sections": {p["part"]: render.section_code(secs.get(p["part"], []), classify) for p in parts},
                  "notebook": render.notebook(nb, sections, classify) if nb is not None else ""}
        if rcopy is not None:
            sb = sagebrush.links(cfg, rcopy, sections, [p["part"] for p in parts])
            if sb:
                detail["sagebrush"] = sb
        with open(os.path.join(dirs["detail"], f"{safe}.js"), "w", encoding="utf-8") as f:
            f.write("window.CELLMARK = window.CELLMARK || {};\nCELLMARK.detail = CELLMARK.detail || {};\n"
                    f"CELLMARK.detail[{json.dumps(sid)}] = " + json.dumps(detail, ensure_ascii=False) + ";\n")
        entry = {"id": sid, "name": name, "first_name": res.get("first_name", ""),
                 "last_name": res.get("last_name", ""), "total": total, "provisional": prov,
                 "flags": res.get("flags", []), "n_cell_errors": res.get("n_cell_errors", 0),
                 "params": res.get("params") or {}, "report": "reports/" + urllib.parse.quote(rname),
                 "detail": f"data/s/{urllib.parse.quote(safe)}.js",
                 "parts": [{"part": p["part"], "points": p["points"], "earned": p["earned"], "status": p["status"],
                            "comment": p["comment"], "subs": [_sub_data(s) for s in p["subs"]]} for p in parts]}
        if nb is not None:
            copy_path = os.path.join(dirs["notebooks"], f"{safe}.ipynb")
            write_nb(rcopy, copy_path)
            entry["notebook"] = f"notebooks/{urllib.parse.quote(safe)}.ipynb"
            entry["jupyter"] = _jupyter_link(cfg, copy_path)
        sub = os.path.join(paths.submissions, f"{sid}.ipynb")
        if os.path.exists(sub):
            shutil.copy2(sub, os.path.join(dirs["notebooks"], f"{safe}.submitted.ipynb"))
            entry["submitted"] = f"notebooks/{urllib.parse.quote(safe)}.submitted.ipynb"
        students.append(entry)

    built = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    exam = {"exam_id": cfg["exam_id"], "title": cfg.get("title") or cfg["exam_id"], "language": cfg["language"],
            "ui": U, "status": cat["status"], "flags": flags_desc, "max_total": cfg.max_total,
            "pass_mark": cfg.pass_mark, "built": built,
            "sagebrush": bool((cfg.get("site") or {}).get("sagebrush")),
            "build_id": hashlib.sha256(json.dumps(students, sort_keys=True).encode()).hexdigest()[:12],
            "statements": {sec: render.markdown(md) for sec, md in statements.items()},
            "parts": [{"part": p, "points": float(cfg["parts"][p]["points"]),
                       "subparts": [{"key": s.key, "sub": s.sub, "label": s.label, "points": s.points,
                                     "manual": s.manual} for s in cfg.subparts(p)]} for p in cfg["parts"]]}
    with open(os.path.join(dirs["data"], "exam.js"), "w", encoding="utf-8") as f:
        f.write(_js("exam", exam))
    with open(os.path.join(dirs["data"], "students.js"), "w", encoding="utf-8") as f:
        f.write(_js("students", students))
    with open(os.path.join(dirs["data"], "config.js"), "w", encoding="utf-8") as f:
        f.write(_js("config", config_data(cfg)))
    with open(os.path.join(dirs["data"], "review.js"), "w", encoding="utf-8") as f:
        review = store.load(paths.review)
        review["exam_id"] = review.get("exam_id") or cfg["exam_id"]
        f.write(_js("review", review))

    title = cfg.get("title") or cfg["exam_id"]
    scripts = ("<script src='data/exam.js'></script><script src='data/students.js'></script>"
               "<script src='data/review.js'></script><script src='assets/review.js'></script>"
               "<script src='assets/app.js'></script>")
    class_size = _class_size(cfg)
    legend = ("<div class='legend'>" + "".join(
        f"<span><span class='chip inline {k}'>&nbsp;</span>{render.esc(U['outcome_' + k])}</span>"
        for k in ("correct", "partial", "wrong", "blank", "pending"))
        + f"<span><span class='chip inline blank rev'>x<sup>R</sup></span>{render.esc(U['legend_revised'])}</span>"
        f"<span><span class='chip inline blank flagged'>&nbsp;</span>{render.esc(U['legend_flagged'])}</span>"
        f"<span>{render.esc(U['legend_provisional'])}</span></div>")
    tiles = headline_tiles(cfg, U, summary, class_size, full=False) if summary else ""
    pending = sum(1 for s in students for p in s["parts"] for b in p["subs"] if b["flags"] and not b["reviewed"])
    with open(os.path.join(site, "index.html"), "w", encoding="utf-8") as f:
        f.write(_head(f"{U['overview']} — {title}", cfg, scripts) + "<body data-page='index'>"
                f"<h1>{render.esc(U['overview'])} — {render.esc(title)}</h1>"
                f"<nav class='top'><a href='grade.html'><b>{render.esc(U['grade'])}</b></a>"
                f"<a href='stats.html'>{render.esc(U['stats'])}</a>"
                f"<a href='config.html'>{render.esc(U['cfg_title'])}</a>"
                f"<span class='pill'><span id='pendingflags'>{pending}</span> "
                f"{render.esc(U['unreviewed_flags'])}</span></nav>"
                f"<div id='savebar'></div><div id='tiles'>{tiles}</div>{legend}<div id='app'></div>"
                f"<p class='muted small'>{render.esc(built)}</p></body></html>")
    with open(os.path.join(site, "student.html"), "w", encoding="utf-8") as f:
        f.write(_head(title, cfg, MATHJAX + scripts) + "<body data-page='student'><div id='savebar'></div>"
                "<div id='app'></div></body></html>")
    with open(os.path.join(site, "grade.html"), "w", encoding="utf-8") as f:
        f.write(_head(f"{U['grade']} — {title}", cfg, MATHJAX + scripts + "<script src='assets/grade.js'></script>")
                + "<body data-page='grade'><div id='savebar'></div><div id='app'></div></body></html>")
    with open(os.path.join(site, "config.html"), "w", encoding="utf-8") as f:
        f.write(_head(f"{U['cfg_title']} — {title}", cfg, scripts.replace(
            "<script src='assets/app.js'>", "<script src='data/config.js'></script><script src='assets/configedit.js'>"
            "</script><script src='assets/app.js'>")) + "<body data-page='config'><div id='app'></div></body></html>")
    with open(os.path.join(site, "stats.html"), "w", encoding="utf-8") as f:
        f.write(build_stats(cfg, cat, summary, class_size,
                            lambda t: (_head(t, cfg, "<script src='assets/app.js'></script>")
                                       + "<body data-page='stats'>"),
                            lambda: "</body></html>"))

    os.makedirs(paths.output, exist_ok=True)
    zpath = os.path.join(paths.output, "feedback.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(dirs["reports"])):
            z.write(os.path.join(dirs["reports"], fn), arcname=fn)
    log(f"  site: {os.path.join(site, 'index.html')} ({len(students)} students); feedback: {zpath}")
