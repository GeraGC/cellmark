/* cellmark review logic for the browser: marks from the review (same rules as cellmark/marking.py), and the
   review store, which saves either through `cellmark serve` (server mode) or in this browser (local mode, with
   export/import of a review file). No DOM code here: it is also loaded by Node in cellmark's tests. */
(function (root) {
  "use strict";

  function clamp01(x) { return Math.min(Math.max(+x, 0), 1); }

  /* Python's round(x, 2), which rounds the exact binary value of x and sends exact ties to the even digit.
     toFixed also rounds the exact value (so 2.675, really 2.67499..., gives 2.67), but sends ties up. A true tie
     is x = m/200 with m odd, exactly representable only when m is a multiple of 25 (0.125, 0.375, ...). */
  function round2(x) {
    var t = x * 200;
    if (Number.isInteger(t) && Math.abs(t) % 2 === 1 && t % 25 === 0) {
      var lo = (t - 1) / 2, hi = (t + 1) / 2;
      return (lo % 2 === 0 ? lo : hi) / 100;
    }
    return parseFloat(x.toFixed(2));
  }

  function entryOf(review, sid) {
    var e = (review && review.students && review.students[sid]) || {};
    return {subparts: e.subparts || {}, comments: e.comments || {}};
  }

  /* A copy of a student (as in data/students.js) with marks recomputed from the review entry. */
  function remark(student, review) {
    var e = entryOf(review, student.id);
    var s = JSON.parse(JSON.stringify(student));
    var total = 0, provisional = false;
    s.parts.forEach(function (p) {
      var sum = 0;
      p.subs.forEach(function (b) {
        var r = e.subparts[b.key] || null;
        b.review = r;
        b.reviewed = !!(r && r.reviewed);
        if (r && r.score !== null && r.score !== undefined) {
          b.earned = b.points * clamp01(r.score);
          b.status = "revised";
        } else {
          b.earned = b.auto_earned;
          b.status = b.auto_status;
        }
        if (b.status === "pending") provisional = true;
        b.flags = (b.base_flags || b.flags || []).filter(function (f) { return f.code !== "AUTO_CHANGED"; });
        if (r && r.auto_score !== null && r.auto_score !== undefined && b.points &&
            Math.abs(r.auto_score - b.auto_earned / b.points) > 1e-6) {
          b.flags.push({code: "AUTO_CHANGED", message: "the automatic mark changed after the review (" +
            Math.round(r.auto_score * b.points * 1000) / 1000 + " -> " + Math.round(b.auto_earned * 1000) / 1000 + ")"});
        }
        sum += b.earned;
      });
      p.earned = round2(sum);
      var st = p.subs.map(function (b) { return b.status; });
      if (st.indexOf("pending") >= 0) p.status = "pending";
      else if (st.every(function (x) { return x === "blank" || x === "undefined" || x === "missing"; })) p.status = "blank";
      else if (st.indexOf("revised") >= 0) p.status = "revised";
      else if (p.earned >= p.points - 1e-9) p.status = "correct";
      else if (p.earned > 0) p.status = "partial";
      else p.status = "wrong";
      var c = e.comments[p.part];
      p.comment = c ? (c.text || "") : "";
      p.comment_entry = c || null;
      total += p.earned;
    });
    s.total = round2(total);
    s.provisional = provisional;
    return s;
  }

  function now() { return new Date().toISOString().replace(/\.\d{3}Z$/, "Z"); }

  function sameValues(edit, cur) {
    if (edit.type === "subpart") {
      var a = edit.score === null || edit.score === undefined ? null : Math.round(edit.score * 1e6) / 1e6;
      var b = !cur || cur.score === null || cur.score === undefined ? null : Math.round(cur.score * 1e6) / 1e6;
      return a === b && !!edit.reviewed === !!(cur && cur.reviewed);
    }
    return (edit.text || "").trim() === ((cur && cur.text) || "").trim();
  }

  function slot(review, edit) {
    review.students = review.students || {};
    var st = review.students[edit.student] = review.students[edit.student] || {subparts: {}, comments: {}};
    st.subparts = st.subparts || {};
    st.comments = st.comments || {};
    return edit.type === "subpart" ? [st.subparts, edit.key] : [st.comments, edit.part];
  }

  function current(review, edit) { var s = slot(review, edit); return s[0][s[1]] || null; }

  /* Write the state of an edit into a review object (no conflict checks: the server or the import does those). */
  function put(review, edit, state) {
    var s = slot(review, edit);
    if (state) s[0][s[1]] = state; else delete s[0][s[1]];
  }

  function stateOf(edit) {
    if (edit.type === "subpart") {
      if ((edit.score === null || edit.score === undefined) && !edit.reviewed) return null;
      var st = {score: edit.score === undefined ? null : edit.score, reviewed: !!edit.reviewed, by: edit.by, at: edit.at};
      if (edit.auto_score !== undefined && edit.auto_score !== null) st.auto_score = edit.auto_score;
      return st;
    }
    var t = (edit.text || "").trim();
    return t ? {text: t, by: edit.by, at: edit.at} : null;
  }

  function editKey(e) { return e.type + "|" + e.student + "|" + (e.key || e.part); }

  /* The review store. opts: {examId, buildId, base (review), storage (localStorage-like), server (fetch wrapper or null)} */
  function Store(opts) {
    this.examId = opts.examId;
    this.buildId = opts.buildId;
    this.base = JSON.parse(JSON.stringify(opts.base || {version: 2, students: {}}));
    this.storage = opts.storage || null;
    this.server = opts.server || null;
    this.listeners = [];
    this.history = [];
    this.pending = this._load();
    this._prune();
  }
  Store.prototype._k = function (name) { return "cellmark:" + this.examId + ":" + name; };
  Store.prototype._load = function () {
    if (!this.storage) return [];
    try { return JSON.parse(this.storage.getItem(this._k("edits")) || "[]"); } catch (e) { return []; }
  };
  Store.prototype._save = function () {
    if (this.storage) this.storage.setItem(this._k("edits"), JSON.stringify(this.pending));
  };
  /* Drop local edits the base already has (after the teacher imported them and rebuilt the site). */
  Store.prototype._prune = function () {
    var self = this;
    this.pending = this.pending.filter(function (e) { return !sameValues(e, current(self.base, e)); });
    this._save();
  };
  Store.prototype.review = function () {
    var r = JSON.parse(JSON.stringify(this.base));
    this.pending.forEach(function (e) { put(r, e, stateOf(e)); });
    return r;
  };
  Store.prototype.on = function (fn) { this.listeners.push(fn); };
  Store.prototype._emit = function (what, extra) {
    var self = this;
    this.listeners.forEach(function (fn) { fn(what, self, extra); });
  };
  Store.prototype.reviewer = function () { return (this.storage && this.storage.getItem("cellmark:reviewer")) || ""; };
  Store.prototype.setReviewer = function (name) { if (this.storage) this.storage.setItem("cellmark:reviewer", name); };

  /* Record an edit: {type, student, key|part, score, reviewed | text, auto_score}. */
  Store.prototype.edit = function (edit, noHistory) {
    var e = JSON.parse(JSON.stringify(edit));
    e.by = e.by || this.reviewer();
    e.at = now();
    var eff = this.review();
    var cur = current(eff, e);
    if (sameValues(e, cur)) return Promise.resolve({unchanged: true});
    if (!noHistory) this.history.push({type: e.type, student: e.student, key: e.key, part: e.part,
      score: cur ? cur.score : null, reviewed: cur ? !!cur.reviewed : false, text: cur ? cur.text : "",
      auto_score: e.auto_score});
    var baseCur = current(this.base, e);
    var k = editKey(e), prior = null;
    this.pending = this.pending.filter(function (p) { if (editKey(p) === k) { prior = p; return false; } return true; });
    e.base_at = prior ? prior.base_at : (baseCur ? baseCur.at : null);
    if (!sameValues(e, baseCur)) this.pending.push(e);  // back to the saved state: nothing left to save
    this._save();
    this._emit("edit");
    return this.server ? this.flush() : Promise.resolve({local: true});
  };
  Store.prototype.undo = function () {
    var h = this.history.pop();
    return h ? this.edit(h, true) : Promise.resolve(null);
  };
  /* Server mode: send the pending edits; applied ones move to the base, conflicts are reported. */
  Store.prototype.flush = function () {
    var self = this;
    if (!this.server || !this.pending.length) return Promise.resolve({});
    var batch = this.pending.slice();
    return this.server.post("api/edits", {edits: batch}).then(function (res) {
      var sent = {};
      batch.forEach(function (e) { sent[editKey(e)] = e; });
      (res.applied || []).forEach(function (a) { put(self.base, a.edit, a.state); });
      (res.conflicts || []).forEach(function (c) { put(self.base, c.edit, c.current); });
      self.pending = self.pending.filter(function (p) { return !sent[editKey(p)] || sent[editKey(p)] !== p; });
      self._save();
      self._emit(res.conflicts && res.conflicts.length ? "conflict" : "saved", res);
      return res;
    }, function (err) {
      self._emit("offline", err);
      return {error: String(err)};
    });
  };
  Store.prototype.exportFile = function () {
    var sub = [], com = [];
    this.pending.forEach(function (e) {
      var o = JSON.parse(JSON.stringify(e));
      delete o.type;
      (e.type === "subpart" ? sub : com).push(o);
    });
    return {cellmark_review: 1, exam_id: this.examId, build_id: this.buildId, reviewer: this.reviewer(),
            exported_at: now(), subparts: sub, comments: com};
  };
  Store.prototype.importFile = function (data) {
    if (!data || data.cellmark_review !== 1) throw new Error("not a cellmark review file");
    if (data.exam_id !== this.examId) throw new Error("this review file is for another exam (" + data.exam_id + ")");
    var self = this, n = 0;
    (data.subparts || []).map(function (e) { return Object.assign({type: "subpart"}, e); })
      .concat((data.comments || []).map(function (e) { return Object.assign({type: "comment"}, e); }))
      .forEach(function (e) {
        var k = editKey(e);
        self.pending = self.pending.filter(function (p) { return editKey(p) !== k; });
        self.pending.push(e);
        n++;
      });
    this._prune();
    this._emit("import");
    return n;
  };

  var api = {remark: remark, round2: round2, Store: Store, now: now, sameValues: sameValues};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.CellmarkReview = api;
})(typeof window !== "undefined" ? window : this);
