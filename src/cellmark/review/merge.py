"""Applying reviewer edits to review.json: the same rules for `cellmark serve` and `cellmark import-review`.

An edit sets one entry completely:
    {"type": "subpart", "student": "123", "key": "1a.rank", "score": 0.5 | null, "reviewed": true,
     "auto_score": 0.0, "by": "reviewer", "at": "2026-...Z", "base_at": "2026-...Z" | null}
    {"type": "comment", "student": "123", "part": "1a", "text": "...", "by": ..., "at": ..., "base_at": ...}
score is a fraction of the subpart's maximum (null: keep the automatic mark); an entry with no score, not reviewed
(or an empty comment) is removed. base_at is the version of the entry the reviewer saw when editing.

For each edit, in order:
- same values as the current entry: nothing to do;
- the current entry is the version the reviewer saw (current.at == base_at), or it was written by the same
  reviewer earlier: applied (an edit older than the current entry by the same reviewer is skipped as stale);
- otherwise someone else changed it in between: a conflict. It is not applied (unless prefer="incoming") and is
  reported with both versions.
Every applied edit is appended to the journal (review.log.jsonl) with the previous state.
"""
import copy
import json

from . import store

EXPORT_FORMAT = 1


def _values(e, typ):
    if not e:
        return None
    if typ == "subpart":
        s = e.get("score")
        return (None if s is None else round(float(s), 6), bool(e.get("reviewed")))
    return (e.get("text") or "").strip()


def _empty(vals, typ):
    return vals is None or (vals == (None, False) if typ == "subpart" else vals == "")


def _slot(review, edit):
    st = review.setdefault("students", {}).setdefault(edit["student"], {"subparts": {}, "comments": {}})
    st.setdefault("subparts", {})
    st.setdefault("comments", {})
    if edit["type"] == "subpart":
        return st["subparts"], edit["key"]
    return st["comments"], edit["part"]


def validate_edit(edit, cfg=None):
    t = edit.get("type")
    if t not in ("subpart", "comment") or not edit.get("student"):
        return "not a subpart or comment edit"
    if t == "subpart":
        if not edit.get("key") or "." not in edit["key"]:
            return "missing subpart key"
        s = edit.get("score")
        if s is not None and (not isinstance(s, (int, float)) or not 0 <= s <= 1):
            return f"score must be null or a fraction in [0, 1], got {s!r}"
        if cfg is not None and edit["key"] not in {sp.key for sp in cfg.all_subparts()}:
            return f"{edit['key']} is not a subpart in the config"
    else:
        if not edit.get("part"):
            return "missing part"
        if cfg is not None and edit["part"] not in cfg["parts"]:
            return f"{edit['part']} is not a part in the config"
    return None


def apply_edits(review, edits, source, prefer="current", journal_path=None, cfg=None):
    """Apply edits to the review (in place). Returns (applied, conflicts, skipped, invalid): lists of dicts."""
    applied, conflicts, skipped, invalid = [], [], [], []
    for edit in edits:
        problem = validate_edit(edit, cfg)
        if problem:
            invalid.append(dict(edit, problem=problem))
            continue
        typ = edit["type"]
        slot, k = _slot(review, edit)
        cur = slot.get(k)
        new_vals = _values(edit, typ)
        if _values(cur, typ) == new_vals or (cur is None and _empty(new_vals, typ)):
            skipped.append(dict(edit, why="unchanged"))
            continue
        if cur is not None and cur.get("at") != edit.get("base_at"):
            if cur.get("by") and cur.get("by") == edit.get("by"):
                if (edit.get("at") or "") < (cur.get("at") or ""):
                    skipped.append(dict(edit, why="stale"))
                    continue
            elif prefer != "incoming":
                conflicts.append({"edit": edit, "current": copy.deepcopy(cur)})
                continue
        prev = copy.deepcopy(cur)
        at = edit.get("at") or store.now()
        if _empty(new_vals, typ):
            slot.pop(k, None)
            state = None
        elif typ == "subpart":
            state = {"score": new_vals[0], "reviewed": new_vals[1], "by": edit.get("by", ""), "at": at}
            if edit.get("auto_score") is not None:
                state["auto_score"] = float(edit["auto_score"])
            slot[k] = state
        else:
            state = {"text": new_vals, "by": edit.get("by", ""), "at": at}
            slot[k] = state
        st = review["students"][edit["student"]]
        if not st["subparts"] and not st["comments"]:
            review["students"].pop(edit["student"], None)
        applied.append({"edit": edit, "state": state, "previous": prev})
        if journal_path:
            store.journal(journal_path, {"source": source, "type": typ, "student": edit["student"],
                                         "key": edit.get("key") or edit.get("part"), "state": state,
                                         "previous": prev, "by": edit.get("by", ""), "at": at})
    return applied, conflicts, skipped, invalid


def read_export(path):
    """A review file exported from the site's grading mode: (meta, edits)."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("cellmark_review") != EXPORT_FORMAT:
        raise ValueError(f"{path}: not a review file exported by cellmark's grading mode")
    edits = [dict(e, type="subpart") for e in data.get("subparts", [])] + \
        [dict(e, type="comment") for e in data.get("comments", [])]
    meta = {k: data.get(k) for k in ("exam_id", "build_id", "reviewer", "exported_at")}
    return meta, edits
