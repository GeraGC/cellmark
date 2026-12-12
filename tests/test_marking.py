from cellmark.config import load_config
from cellmark.marking import auto_mark, mark_student

from .conftest import write_config


def test_auto_mark_rules():
    assert auto_mark({"status": "evaluated", "score": 1}, 2, 1) == (2, "correct")
    assert auto_mark({"status": "evaluated", "score": 0.25, "own_score": 1}, 2, 0.5) == (1.0, "own")
    assert auto_mark({"status": "evaluated", "score": 0.75, "own_score": 1}, 2, 0.5) == (1.5, "partial")
    assert auto_mark({"status": "evaluated", "score": 0}, 2, 1) == (0, "wrong")
    assert auto_mark({"status": "blank", "score": 0}, 2, 1) == (0, "blank")
    assert auto_mark({}, 2, 1) == (0, "missing")
    assert auto_mark({"status": "manual", "score": 0}, 2, 1) == (0, "pending")
    assert auto_mark({"status": "evaluated", "score": 1}, 2, 1, manual=True) == (0, "pending")


def res(x=1.0, y=0.0):
    return {"student_id": "7", "flags": [], "parts": {"1a": {"subparts": {
        "x": {"status": "evaluated", "score": x, "flags": []},
        "y": {"status": "evaluated", "score": y, "flags": [{"code": "FORMAT", "message": ""}]}}}}}


def test_mark_student_with_review(tmp_path):
    cfg = load_config(write_config(tmp_path))
    parts, total, prov = mark_student(res(), cfg, {})
    assert total == 0.5 and prov  # 1b is manual: pending
    assert parts[0]["status"] == "partial"
    review = {"students": {"7": {"subparts": {"1a.y": {"score": 0.5, "reviewed": True, "auto_score": 0.0},
                                              "1b._": {"score": 1, "reviewed": True, "auto_score": 0.0}},
                                 "comments": {"1a": {"text": "ok"}}}}}
    parts, total, prov = mark_student(res(), cfg, review)
    assert total == 0.5 + 0.75 + 1 and not prov
    assert parts[0]["status"] == "revised" and parts[0]["comment"] == "ok"
    y = parts[0]["subs"][1]
    assert y["reviewed"] and [f["code"] for f in y["flags"]] == ["FORMAT"]
    # the automatic mark changes after the review: AUTO_CHANGED
    parts, _, _ = mark_student(res(y=0.5), cfg, review)
    assert [f["code"] for f in parts[0]["subs"][1]["flags"]] == ["FORMAT", "AUTO_CHANGED"]
