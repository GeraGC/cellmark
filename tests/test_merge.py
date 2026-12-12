import json

from cellmark.review import merge, store


def sub(student="1", key="1a.x", score=0.5, reviewed=True, by="ann", at="2026-01-01T10:00:00Z", base_at=None):
    return {"type": "subpart", "student": student, "key": key, "score": score, "reviewed": reviewed, "by": by,
            "at": at, "base_at": base_at, "auto_score": 0.0}


def test_apply_conflict_and_supersede(tmp_path):
    review = store.empty("ex")
    jpath = str(tmp_path / "review.json")
    a, c, s, i = merge.apply_edits(review, [sub()], "t", journal_path=jpath)
    assert len(a) == 1 and review["students"]["1"]["subparts"]["1a.x"]["score"] == 0.5
    # the same values again: nothing to do
    a, c, s, i = merge.apply_edits(review, [sub(at="2026-01-01T11:00:00Z")], "t")
    assert not a and s[0]["why"] == "unchanged"
    # another reviewer who saw an older version (base_at None): conflict, stored version kept
    a, c, s, i = merge.apply_edits(review, [sub(score=1, by="bob", at="2026-01-01T12:00:00Z")], "t")
    assert not a and len(c) == 1 and review["students"]["1"]["subparts"]["1a.x"]["score"] == 0.5
    # ... unless prefer="incoming"
    a, c, s, i = merge.apply_edits(review, [sub(score=1, by="bob", at="2026-01-01T12:00:00Z")], "t", prefer="incoming")
    assert len(a) == 1 and review["students"]["1"]["subparts"]["1a.x"]["by"] == "bob"
    # bob again, having seen his own version: applied; an older edit of his: stale
    cur_at = review["students"]["1"]["subparts"]["1a.x"]["at"]
    a, c, s, i = merge.apply_edits(review, [sub(score=0, by="bob", at="2026-01-01T13:00:00Z", base_at=cur_at)], "t")
    assert len(a) == 1
    a, c, s, i = merge.apply_edits(review, [sub(score=0.25, by="bob", at="2026-01-01T09:00:00Z")], "t")
    assert not a and s[0]["why"] == "stale"
    # back to "automatic, not reviewed" removes the entry (and the student when empty)
    cur_at = review["students"]["1"]["subparts"]["1a.x"]["at"]
    a, c, s, i = merge.apply_edits(review, [sub(score=None, reviewed=False, by="bob", at="2026-01-02T00:00:00Z",
                                                base_at=cur_at)], "t", journal_path=jpath)
    assert len(a) == 1 and review["students"] == {}
    lines = (tmp_path / "review.log.jsonl").read_text().splitlines()
    assert len(lines) == 2 and json.loads(lines[1])["state"] is None


def test_comments_and_invalid():
    review = store.empty("ex")
    edits = [{"type": "comment", "student": "1", "part": "1a", "text": "  good  ", "by": "ann", "at": "t1"},
             sub(score=2), {"type": "other"}, sub(key="nodot")]
    a, c, s, i = merge.apply_edits(review, edits, "t")
    assert review["students"]["1"]["comments"]["1a"]["text"] == "good"
    assert len(a) == 1 and len(i) == 3


def test_read_export(tmp_path):
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"cellmark_review": 1, "exam_id": "ex", "reviewer": "ann",
                             "subparts": [dict(sub(), type=None)], "comments": [{"student": "1", "part": "1a",
                                                                                "text": "x"}]}))
    meta, edits = merge.read_export(str(p))
    assert meta["exam_id"] == "ex" and [e["type"] for e in edits] == ["subpart", "comment"]
