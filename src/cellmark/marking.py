"""From the grader's facts (results) and the review to points. Pure functions.

Every score is a fraction of the subpart's maximum, so changing points or weights in the config rescales
everything, including the review. For each subpart the first rule that applies wins:
  reviewed points > automatic fully correct > carry-forward (own_score x carry_forward_fraction) > partial > 0.
"""
import json
import os

from .intake import load_roster

AUTO_STATUSES = ("correct", "partial", "own", "wrong", "blank", "undefined", "missing", "pending")


def auto_mark(rec, pts, cf, manual=False):
    """(points, status) of one subpart from the grader's record."""
    if manual or (rec and rec.get("status") == "manual"):
        return 0.0, "pending"
    if not rec:
        return 0.0, "missing"
    if rec["status"] in ("blank", "undefined"):
        return 0.0, rec["status"]
    s, own = float(rec.get("score", 0)), float(rec.get("own_score") or 0)
    if s >= 1:
        return pts, "correct"
    if cf * own > s:
        return pts * cf * own, "own"
    if s > 0:
        return pts * s, "partial"
    return 0.0, "wrong"


def _clamp01(x):
    return min(max(float(x), 0.0), 1.0)


def mark_student(res, cfg, review):
    """(parts, total, provisional). parts: [{part, points, earned, status, subs: [...], comment}]."""
    cf = float(cfg["marking"].get("carry_forward_fraction", 0))
    entry = (review.get("students") or {}).get(res["student_id"], {})
    rsubs, rcom = entry.get("subparts", {}), entry.get("comments", {})
    parts, total, provisional = [], 0.0, False
    for part, pc in cfg["parts"].items():
        precs = res.get("parts", {}).get(part, {}).get("subparts", {})
        subs = []
        for sp in cfg.subparts(part):
            rec = precs.get(sp.sub, {})
            auto_e, auto_st = auto_mark(rec, sp.points, cf, sp.manual)
            r = rsubs.get(sp.key) or {}
            earned, status = auto_e, auto_st
            if r.get("score") is not None:
                earned, status = sp.points * _clamp01(r["score"]), "revised"
            if status == "pending":
                provisional = True
            flags = list(rec.get("flags", []))
            if r and r.get("auto_score") is not None and sp.points and \
                    abs(r["auto_score"] - auto_e / sp.points) > 1e-6:
                flags.append({"code": "AUTO_CHANGED", "message":
                              f"the automatic mark changed after the review ({r['auto_score'] * sp.points:.3g} -> "
                              f"{auto_e:.3g})"})
            subs.append({"key": sp.key, "sub": sp.sub, "label": sp.label, "points": sp.points, "earned": earned,
                         "status": status, "auto_earned": auto_e, "auto_status": auto_st, "rec": rec,
                         "reviewed": bool(r.get("reviewed")), "flags": flags})
        earned = round(sum(s["earned"] for s in subs), 2)
        pts = float(pc["points"])
        if any(s["status"] == "pending" for s in subs):
            status = "pending"
        elif all(s["status"] in ("blank", "undefined", "missing") for s in subs):
            status = "blank"
        elif any(s["status"] == "revised" for s in subs):
            status = "revised"
        elif earned >= pts - 1e-9:
            status = "correct"
        elif earned > 0:
            status = "partial"
        else:
            status = "wrong"
        total += earned
        com = rcom.get(part)
        parts.append({"part": part, "points": pts, "earned": earned, "status": status, "subs": subs,
                      "comment": (com.get("text", "") if isinstance(com, dict) else (com or ""))})
    return parts, round(total, 2), provisional


def pending_flags(parts):
    return sum(1 for p in parts for s in p["subs"] if s["flags"] and not s["reviewed"])


def load_results(cfg, paths, only=None):
    """Results of every student, sorted by last name. Names come from the roster (class list) when there is
    one, otherwise from what the student typed in the notebook (config students.name_vars)."""
    roster = load_roster(paths.roster)
    name_vars = cfg["students"].get("name_vars") or {}
    out = []
    if not os.path.isdir(paths.results):
        return out
    for fn in sorted(os.listdir(paths.results)):
        if not fn.endswith(".json") or (only and fn[:-5] not in only):
            continue
        with open(os.path.join(paths.results, fn), encoding="utf-8") as f:
            res = json.load(f)
        r = roster.get(res["student_id"])
        typed = res.get("names") or {}
        for field in ("first_name", "last_name"):
            res[field] = (r or {}).get(field) or typed.get(name_vars.get(field, ""), "") or ""
        if r:
            res["original_file"] = r.get("original_file")
        out.append(res)
    out.sort(key=lambda r: ((r.get("last_name") or "").lower(), r["student_id"]))
    return out


def student_name(res):
    return f"{res.get('last_name', '')}, {res.get('first_name', '')}".strip(", ")
