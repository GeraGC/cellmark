"""review.json: the current state of the review, plus an append-only journal of every change.

    {"version": 2, "exam_id": "...",
     "students": {"<id>": {"subparts": {"1a.dim_V": {"score": 0.5, "reviewed": true, "auto_score": 0.0,
                                                    "by": "...", "at": "2026-12-12T10:00:00Z"}},
                           "comments": {"1a": {"text": "...", "by": "...", "at": "..."}}}}}

score is a fraction of the subpart's maximum (null: keep the automatic mark). auto_score is the automatic
fraction when the entry was written, to detect later changes (AUTO_CHANGED).
"""
import datetime
import json
import os
import shutil
import tempfile

VERSION = 2


def empty(exam_id=None):
    return {"version": VERSION, "exam_id": exam_id, "students": {}}


def load(path):
    if not os.path.exists(path):
        return empty()
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("version") != VERSION or "students" not in data:
        raise ValueError(f"{path}: not a cellmark review file (version {VERSION})")
    return data


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def save(path, data, backup=True):
    """Atomic write; the previous file is kept as a timestamped .bak."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if backup and os.path.exists(path):
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(path, f"{path}.{stamp}.bak")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".review-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, path)


def journal(path, event):
    """Append one change to review.log.jsonl, next to review.json."""
    log = os.path.splitext(path)[0] + ".log.jsonl"
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(event, at=event.get("at") or now()), ensure_ascii=False) + "\n")
