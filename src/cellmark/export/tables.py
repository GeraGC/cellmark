"""marks.json (everything the site needs), output/summary.csv and output/grades.csv."""
import csv
import json
import os

from ..i18n import flag_code
from ..marking import load_results, mark_student, pending_flags, student_name
from ..review import store


def check_review(cfg, review, results, log=print):
    """Warn about review entries that would be silently ignored."""
    known = {r["student_id"] for r in results}
    keys = {s.key for s in cfg.all_subparts()}
    for sid, e in (review.get("students") or {}).items():
        if sid not in known:
            log(f"  [warn] review: student {sid} has no results (ignored)")
        for k in e.get("subparts", {}):
            if k not in keys:
                log(f"  [warn] review: {sid} {k} is not a subpart in the config (ignored)")
        for p in e.get("comments", {}):
            if p not in cfg["parts"]:
                log(f"  [warn] review: comment for {sid} {p}, not a part in the config (ignored)")


def compute(cfg, paths, only=None, log=print):
    """[(result, parts, total, provisional)] with the current review."""
    review = store.load(paths.review)
    results = load_results(cfg, paths, only)
    if not only:
        check_review(cfg, review, results, log)
    return [(res, *mark_student(res, cfg, review)) for res in results]


def write_tables(cfg, paths, summary, log=print):
    os.makedirs(paths.output, exist_ok=True)
    marks = []
    for res, parts, total, prov in summary:
        marks.append({"student_id": res["student_id"], "first_name": res.get("first_name", ""),
                      "last_name": res.get("last_name", ""), "total": total, "provisional": prov,
                      "flags": res.get("flags", []), "n_cell_errors": res.get("n_cell_errors", 0),
                      "parts": [{k: v for k, v in p.items() if k != "subs"} | {"subs": [
                          {k: v for k, v in s.items() if k != "rec"} | {"rec": s["rec"]} for s in p["subs"]]}
                          for p in parts]})
    with open(paths.marks, "w", encoding="utf-8") as f:
        json.dump({"exam_id": cfg["exam_id"], "students": marks}, f, indent=1, ensure_ascii=False)
    part_names = list(cfg["parts"])
    with open(os.path.join(paths.output, "summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "last_name", "first_name", "original_file"] + part_names
                   + ["total", "provisional", "reviewed", "pending_flags", "cell_errors", "student_flags"])
        for res, parts, total, prov in summary:
            w.writerow([res["student_id"], res.get("last_name", ""), res.get("first_name", ""),
                        res.get("original_file") or res.get("source_file", "")]
                       + [p["earned"] for p in parts]
                       + [total, "yes" if prov else "",
                          " ".join(s["key"] for p in parts for s in p["subs"] if s["status"] == "revised"),
                          pending_flags(parts), res.get("n_cell_errors", ""),
                          " | ".join(flag_code(f) for f in res.get("flags", []))])
    with open(os.path.join(paths.output, "review.csv"), "w", newline="", encoding="utf-8") as f:
        # one row per student and subpart, for people who prefer a spreadsheet (read-only: edits are not imported)
        w = csv.writer(f)
        w.writerow(["id", "name", "part", "subpart", "label", "max", "auto", "auto_status", "reviewed_points",
                    "reviewed", "points", "flags", "part_comment", "answer"])
        for res, parts, _, _ in summary:
            for p in parts:
                for i, s in enumerate(p["subs"]):
                    r = s["rec"]
                    rev = s["status"] == "revised"
                    w.writerow([res["student_id"], student_name(res), p["part"], s["sub"], s["label"],
                                round(s["points"], 4), round(s["auto_earned"], 4), s["auto_status"],
                                round(s["earned"], 4) if rev else "", "x" if s["reviewed"] else "",
                                round(s["earned"], 4), " | ".join(flag_code(f) for f in s["flags"]),
                                p["comment"] if i == 0 else "", (r.get("student_repr") or "").replace("\n", " ")[:300]])
    with open(os.path.join(paths.output, "grades.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "grade"])
        for res, _, total, _ in summary:
            w.writerow([res["student_id"], f"{total:.2f}"])
    n = len(summary)
    prov = sum(1 for s in summary if s[3])
    flagged = sum(pending_flags(s[1]) for s in summary)
    log(f"  {n} student(s): {paths.marks}; {os.path.join(paths.output, 'summary.csv')}; "
        f"{os.path.join(paths.output, 'grades.csv')}"
        + (f"; {prov} with manual parts pending (provisional totals)" if prov else "")
        + (f"; {flagged} flagged subpart(s) not yet reviewed" if flagged else ""))


def print_table(summary, cfg, log=print):
    for res, parts, total, prov in summary:
        log(f"  {res['student_id']:>10}  {student_name(res)[:28]:28}  " + " ".join(
            f"{p['part']}={p['earned']:g}" for p in parts) + f"  total={total:g}{' *' if prov else ''}")
