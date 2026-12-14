"""Intake: raw submissions -> <submissions>/<id>.ipynb, and the roster (work/roster.csv).

mode "plain":  files carry the student ID in their name: matched by intake.filename_pattern, else one
               token of the name that matches students.id_pattern (exam_123_v2.ipynb); else the ID typed in the
               notebook is used.
mode "moodle": files as Moodle's "Download all submissions" names them:
               "<full name>_<participant id>_assignsubmission_file_<student's file name>"; the ID comes from the
               class list, matched by full name (intake.moodle_fullname), then by an ID in the student's file name.
The raw folder is never modified.
"""
import csv
import json
import os
import re
import shutil
import unicodedata

from .classlist import read_class_list

MOODLE = re.compile(r"^(?P<fullname>.+?)_(?P<pid>\d+)_assignsubmission_file_(?P<student_file>.*)$")
ROSTER_FIELDS = ["id", "first_name", "last_name", "original_file", "normalized_file", "filename_id", "notebook_id",
                 "match", "notes"]


def _key(s):
    s = unicodedata.normalize("NFC", s).casefold()
    return re.sub(r"\s+", " ", s).strip()


def notebook_vars(path, names):
    """Values of simple assignments ``NAME = "..."`` / ``ID = 123`` in the code cells (read, never executed)."""
    found = {}
    try:
        with open(path, encoding="utf-8") as f:
            nb = json.load(f)
    except Exception:  # noqa: BLE001
        return found
    rx = {n: re.compile(r"^\s*%s\s*=\s*([\"']?)(.*?)\1\s*(?:#.*)?$" % re.escape(n), re.M) for n in names}
    for c in nb.get("cells", []):
        if c.get("cell_type") != "code":
            continue
        src = "".join(c.get("source", ""))
        for n, r in rx.items():
            if n not in found:
                m = r.search(src)
                if m and m.group(2).strip():
                    found[n] = m.group(2).strip()
    return found


def load_roster(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f) if r.get("id")}


def run_intake(cfg, paths, log=print):
    """Copy and rename the raw submissions; write the roster. Returns the number of problems."""
    src = paths.submissions_raw
    if not os.path.isdir(src):
        raise SystemExit(f"raw submissions folder not found: {src}")
    os.makedirs(paths.submissions, exist_ok=True)
    os.makedirs(os.path.dirname(paths.roster), exist_ok=True)
    st, it = cfg["students"], cfg["intake"]
    id_rx = re.compile(st["id_pattern"])
    fn_rx = re.compile(it["filename_pattern"])
    name_vars = st.get("name_vars") or {}
    students = []
    cl = cfg["class_list"]
    if cl.get("file"):
        students = read_class_list(cfg.input_path(cl["file"]), cl["columns"])
    by_id = {s["id"]: s for s in students}
    by_name = {_key(it["moodle_fullname"].format(**s)): s for s in students}

    def ids_in(text):
        """IDs written in a file name, as whole tokens (split at separators, then also at _ . -)."""
        stem = os.path.splitext(text)[0]
        found = []
        for sep in (r"[^A-Za-z0-9_.-]+", r"[^A-Za-z0-9]+"):
            found += [t for t in re.split(sep, stem) if t and id_rx.fullmatch(t) and t not in found]
        return found

    rows, problems = [], 0
    for fn in sorted(os.listdir(src), key=_key):
        if not fn.lower().endswith(".ipynb"):
            continue
        path = os.path.join(src, fn)
        nbv = notebook_vars(path, [st["id_var"]] + list(name_vars.values()))
        nb_id = nbv.get(st["id_var"], "")
        notes, sid, how, fn_ids = [], None, "", []
        if it["mode"] == "moodle":
            m = MOODLE.match(unicodedata.normalize("NFC", fn))
            fullname, sfile = (m.group("fullname"), m.group("student_file")) if m else ("", fn)
            fn_ids = ids_in(sfile)
            s = by_name.get(_key(fullname))
            if s:
                sid, how = s["id"], "name"
            else:
                cands = [i for i in fn_ids if not by_id or i in by_id]
                if len(cands) == 1:
                    sid, how = cands[0], "filename_id"
        else:
            m = fn_rx.match(fn)
            if m:
                sid, how = m.group("id"), "filename"
                fn_ids = [sid]
            else:
                fn_ids = ids_in(fn)
                cands = [i for i in fn_ids if not by_id or i in by_id]
                if len(cands) == 1:
                    sid, how = cands[0], "filename_id"
        if sid is None and nb_id and id_rx.fullmatch(nb_id) and (not by_id or nb_id in by_id):
            sid, how = nb_id, "notebook_id"
        if sid is None or not id_rx.fullmatch(sid):
            log(f"  [ERROR] cannot identify the student of {fn}")
            problems += 1
            rows.append(dict(id="", original_file=fn, match="UNMATCHED", filename_id=" ".join(fn_ids),
                             notebook_id=nb_id, notes="not copied"))
            continue
        if fn_ids and sid not in fn_ids:
            notes.append(f"file name ID {'/'.join(fn_ids)} != {sid}")
        if nb_id and nb_id != sid:
            notes.append(f"notebook ID {nb_id} != {sid}")
        elif not nb_id:
            notes.append("no ID in the notebook")
        s = by_id.get(sid)
        if by_id and not s:
            notes.append("not in the class list")
        first = s["first_name"] if s else nbv.get(name_vars.get("first_name", ""), "")
        last = s["last_name"] if s else nbv.get(name_vars.get("last_name", ""), "")
        rows.append(dict(id=sid, first_name=first, last_name=last, original_file=fn,
                         normalized_file=f"{sid}.ipynb", filename_id=" ".join(fn_ids), notebook_id=nb_id,
                         match=how, notes="; ".join(notes)))
    seen = {}
    for r in rows:
        if r["id"]:
            seen.setdefault(r["id"], []).append(r["original_file"])
    for sid, fns in seen.items():
        if len(fns) > 1:
            log(f"  [ERROR] ID {sid} matched by several files (none copied): {fns}")
            problems += 1
    for r in rows:
        if r["id"] and len(seen[r["id"]]) == 1:
            shutil.copy2(os.path.join(src, r["original_file"]), os.path.join(paths.submissions, r["normalized_file"]))
    with open(paths.roster, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ROSTER_FIELDS)
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        if r.get("notes") and r["id"]:
            log(f"  {r['id']}  {r.get('last_name', '')}, {r.get('first_name', '')}: {r['notes']}")
    missing = [s for s in students if s["id"] not in seen]
    if missing:
        log("  no submission: " + "; ".join(f"{s['last_name']}, {s['first_name']} ({s['id']})" for s in missing))
    log(f"  {sum(1 for r in rows if r['id'])} submission(s) -> {paths.submissions}; roster: {paths.roster}")
    return problems
