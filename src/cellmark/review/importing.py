"""`cellmark import-review FILE...`: merge review files exported from the grading mode into review.json."""
import os

from . import merge, store


def import_review(cfg, paths, files, prefer="current", dry_run=False, log=print):
    """Returns the number of conflicts (0: everything applied or already there)."""
    review = store.load(paths.review)
    review.setdefault("exam_id", cfg["exam_id"])
    n_applied = n_conflicts = 0
    for path in files:
        meta, edits = merge.read_export(path)
        if meta["exam_id"] != cfg["exam_id"]:
            raise SystemExit(f"{path}: exported from exam {meta['exam_id']!r}, this is {cfg['exam_id']!r}")
        applied, conflicts, skipped, invalid = merge.apply_edits(
            review, edits, "import:" + os.path.basename(path), prefer=prefer,
            journal_path=None if dry_run else paths.review, cfg=cfg)
        stale = sum(1 for s in skipped if s.get("why") == "stale")
        log(f"  {os.path.basename(path)} ({meta.get('reviewer') or '?'}, {meta.get('exported_at') or '?'}): "
            f"{len(applied)} applied, {len(skipped) - stale} already there, {stale} older than what is stored, "
            f"{len(conflicts)} conflict(s), {len(invalid)} invalid")
        for c in conflicts:
            e, cur = c["edit"], c["current"]
            what = e.get("key") or e.get("part")
            log(f"    [conflict] {e['student']} {what}: stored by {cur.get('by') or '?'} at {cur.get('at')} "
                f"{_show(cur, e['type'])}; this file ({e.get('by') or '?'}, {e.get('at')}) has {_show(e, e['type'])}")
        for i in invalid:
            log(f"    [invalid] {i.get('student')} {i.get('key') or i.get('part')}: {i['problem']}")
        n_applied += len(applied)
        n_conflicts += len(conflicts)
    if n_conflicts:
        log(f"  {n_conflicts} conflict(s): the stored version was kept. Check them in the grading mode, or import "
            "again with --prefer-incoming to take the file's version.")
    if dry_run:
        log("  dry run: nothing saved")
    elif n_applied:
        store.save(paths.review, review, backup=True)
        log(f"  saved {paths.review} (previous version kept as .bak)")
    return n_conflicts


def _show(e, typ):
    if typ == "comment":
        t = (e.get("text") or "").strip()
        return repr(t if len(t) < 60 else t[:57] + "...")
    s = e.get("score")
    return ("auto" if s is None else f"{float(s):.3g} of the max") + (", reviewed" if e.get("reviewed") else "")
