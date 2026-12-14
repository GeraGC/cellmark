/* cellmark grading mode (grade.html): review the automatic marks one subpart at a time.

   Two queues: by question (one subpart, every student: faster and more consistent) and by student (every subpart
   of one student). Filters: "to review" (unreviewed flags, manual parts without points), "not marked reviewed",
   or everything; optionally one flag code. The position is kept in the URL (#q=1a.rank&i=3 or #s=ID&p=1a).
   Edits go through the review store (review.js): to `cellmark serve`, or to this browser for exporting. */
(function () {
  "use strict";

  window.cellmarkGrade = function () {
    var S = window.cellmarkSite, C = window.CELLMARK, E = C.exam, U = E.ui, store = C.store;
    var esc = S.esc, g = S.g, $ = S.$, fill = S.fill;
    var root = $("#app");
    var subs = [];  // every subpart of the exam, in order
    E.parts.forEach(function (p) { p.subparts.forEach(function (b) { subs.push({part: p.part, key: b.key, label: b.label}); }); });
    var state = {mode: "question", key: subs.length ? subs[0].key : null, student: null, part: null,
                 filter: "todo", flag: "", i: 0, msg: ""};
    var all = [];

    function readHash() {
      var h = new URLSearchParams(location.hash.slice(1));
      if (h.get("q")) { state.mode = "question"; state.key = h.get("q"); }
      if (h.get("s")) { state.mode = "student"; state.student = h.get("s"); state.part = h.get("p"); }
      if (h.get("f")) state.filter = h.get("f");
      if (h.get("i")) state.i = +h.get("i") || 0;
    }
    function writeHash() {
      var h = state.mode === "question" ? "q=" + encodeURIComponent(state.key) : "s=" + encodeURIComponent(state.student);
      h += "&f=" + state.filter + "&i=" + state.i;
      history.replaceState(null, "", "#" + h);
    }

    function needsReview(b) { return (b.flags.length && !b.reviewed) || b.status === "pending"; }
    function keep(b) {
      if (state.flag && !b.flags.some(function (f) { return f.code === state.flag; })) return false;
      if (state.filter === "todo") return needsReview(b);
      if (state.filter === "unreviewed") return !b.reviewed;
      return true;
    }
    function findSub(s, key) {
      for (var i = 0; i < s.parts.length; i++)
        for (var j = 0; j < s.parts[i].subs.length; j++)
          if (s.parts[i].subs[j].key === key) return {p: s.parts[i], b: s.parts[i].subs[j]};
      return null;
    }
    /* The queue: [{s, p, b}] in the current mode and filter. Items stay while they are being edited. */
    var sticky = {};
    function queue() {
      var items = [];
      if (state.mode === "question") {
        all.forEach(function (s) {
          var f = findSub(s, state.key);
          if (f && (keep(f.b) || sticky[s.id + "|" + f.b.key])) items.push({s: s, p: f.p, b: f.b});
        });
      } else {
        var s = all.filter(function (x) { return x.id === state.student; })[0] || all[0];
        if (s) {
          state.student = s.id;
          s.parts.forEach(function (p) {
            p.subs.forEach(function (b) { if (keep(b) || sticky[s.id + "|" + b.key]) items.push({s: s, p: p, b: b}); });
          });
        }
      }
      return items;
    }
    function counts(key) {
      var n = 0, t = 0;
      all.forEach(function (s) { var f = findSub(s, key); if (f) { t++; if (needsReview(f.b)) n++; } });
      return {todo: n, total: t};
    }
    function norm(rep) { return (rep || "").replace(/\s+/g, ""); }
    /* Other students with the same answer AND the same automatic verdict: the same answer can be right for one
       student and wrong for another (personal data, carry-forward), so those are never grouped. */
    function sameAnswer(it) {
      var b = it.b;
      if (!b.student_repr) return [];
      return all.filter(function (o) {
        if (o.id === it.s.id) return false;
        var f = findSub(o, b.key);
        return f && norm(f.b.student_repr) === norm(b.student_repr) && f.b.auto_status === b.auto_status &&
          Math.abs(f.b.auto_earned - b.auto_earned) < 1e-9;
      });
    }

    function toolbar() {
      var flagCodes = {};
      all.forEach(function (s) { s.parts.forEach(function (p) { p.subs.forEach(function (b) {
        b.flags.forEach(function (f) { flagCodes[f.code] = 1; }); }); }); });
      var h = "<nav class='top'><a href='index.html'>" + esc(U.back) + "</a>" +
        "<span class='pill'><label><input type='radio' name='mode' value='question'" + (state.mode === "question" ? " checked" : "") +
        "> " + esc(U.by_question) + "</label> <label><input type='radio' name='mode' value='student'" +
        (state.mode === "student" ? " checked" : "") + "> " + esc(U.by_student) + "</label></span>";
      var what = state.mode === "question" ? "question" : "student";
      h += "<button type='button' id='g-prev' data-tip='" + esc(U["prev_" + what]) + "'>‹</button>";
      if (state.mode === "question") {
        h += "<select id='g-key'>" + subs.map(function (b) {
          var c = counts(b.key);
          return "<option value='" + esc(b.key) + "'" + (b.key === state.key ? " selected" : "") + ">" + esc(b.part) + " · " +
            esc(b.label) + (c.todo ? "  (" + c.todo + ")" : "  ✓") + "</option>";
        }).join("") + "</select>";
      } else {
        h += "<select id='g-student'>" + all.map(function (s) {
          var n = 0;
          s.parts.forEach(function (p) { p.subs.forEach(function (b) { if (needsReview(b)) n++; }); });
          return "<option value='" + esc(s.id) + "'" + (s.id === state.student ? " selected" : "") + ">" + esc(s.name || s.id) +
            " (" + esc(s.id) + ")" + (n ? "  (" + n + ")" : "  ✓") + "</option>";
        }).join("") + "</select>";
      }
      h += "<button type='button' id='g-next' data-tip='" + esc(U["next_" + what]) + "'>›</button>";
      h += "<select id='g-filter'>" + ["todo", "unreviewed", "all"].map(function (f) {
        return "<option value='" + f + "'" + (state.filter === f ? " selected" : "") + ">" + esc(U["filter_" + f]) + "</option>";
      }).join("") + "</select><select id='g-flag'><option value=''>" + esc(U.any_flag) + "</option>" +
        Object.keys(flagCodes).sort().map(function (c) {
          return "<option" + (state.flag === c ? " selected" : "") + ">" + esc(c) + "</option>"; }).join("") + "</select></nav>";
      return h;
    }

    function commentBank(part) {
      var freq = {};
      var review = store.review();
      Object.keys(review.students || {}).forEach(function (sid) {
        var c = (review.students[sid].comments || {})[part];
        if (c && c.text) freq[c.text] = (freq[c.text] || 0) + 1;
      });
      return Object.keys(freq).sort(function (a, b) { return freq[b] - freq[a]; }).slice(0, 12);
    }

    function card(it, items) {
      var s = it.s, p = it.p, b = it.b;
      var rv = b.review || {};
      var pts = rv.score !== null && rv.score !== undefined ? g(b.points * rv.score) : "";
      var same = state.mode === "question" ? sameAnswer(it) : [];
      var flags = b.flags.map(function (f) {
        var d = (E.flags || {})[f.code];
        return "<li class='" + (b.reviewed ? "ok" : "") + "'>" + (b.reviewed ? "✓ " : "⚠ ") + "<code>" + esc(f.code) + "</code> " +
          esc(f.message || "") + (d ? " <span class='muted'>— " + esc(d) + "</span>" : "") + "</li>";
      }).join("");
      var notes = (b.notes || []).map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("");
      var key = S.math(b.key_latex, null, "—");
      if (b.auto_status === "own" && b.own_key_latex) key += "<div class='muted small'>" + esc(U.own_key) + "</div>" + S.math(b.own_key_latex);
      var bank = commentBank(p.part);
      var h = "<section class='part gcard'>" +
        "<h3><span>" + esc(state.i + 1) + " / " + items.length + "</span> · <a href='" + esc(S.studentHref(s)) + "#part-" +
        esc(p.part) + "'>" + esc(s.name || "—") + " (" + esc(s.id) + ")</a> · " + esc(U.part) + " " + esc(p.part) + " · " +
        esc(b.label) + " <span class='badge " + b.status + "'>" + esc(S.statusLabel(b.status)) + "</span>" +
        (b.reviewed ? " <span class='muted small'>✓ " + esc(U.reviewed) + "</span>" : "") + "</h3>" +
        "<p class='muted small'>" + esc(U.auto_mark) + ": <b>" + g(b.auto_earned) + " / " + g(b.points) + "</b> (" +
        esc(S.statusLabel(b.auto_status)) + ")" + (rv.by ? " · " + esc(rv.by) + " " + esc(rv.at || "") : "") + "</p>" +
        (flags ? "<ul class='flags'>" + flags + "</ul>" : "") + (notes ? "<ul class='notes'>" + notes + "</ul>" : "") +
        "<div class='g2'><div><div class='muted small'>" + esc(U.answer) + "</div><div class='m'><div>" +
        S.math(b.student_latex, b.student_repr, "—") + "</div></div></div><div><div class='muted small'>" + esc(U.key) +
        "</div><div class='m'><div>" + key + "</div></div></div></div>" +
        "<div class='gctl'><label>" + esc(U.points) + " <input id='g-pts' size='8' value='" + esc(pts) + "' placeholder='" +
        esc(g(b.auto_earned)) + "' title='" + esc(fill(U.points_hint, {max: g(b.points)})) + "'></label> / " + g(b.points) +
        " <button type='button' data-act='auto'>" + esc(U.accept_auto) + " <kbd>a</kbd></button>" +
        "<button type='button' data-act='zero'>0 <kbd>0</kbd></button><button type='button' data-act='half'>½ <kbd>h</kbd></button>" +
        "<button type='button' data-act='full'>" + esc(U.full) + " <kbd>f</kbd></button>" +
        "<label><input type='checkbox' id='g-rev'" + (b.reviewed ? " checked" : "") + "> " + esc(U.mark_reviewed) + " <kbd>r</kbd></label>" +
        "<span id='g-err' class='flags'></span></div>";
      if (same.length) {
        h += "<p class='identical'>" + esc(fill(U.identical, {n: same.length})) +
          " <button type='button' data-act='same'>" + esc(U.apply_identical) + "</button> <span class='muted small'>" +
          same.slice(0, 8).map(function (o) { return esc(o.name || o.id); }).join(", ") + (same.length > 8 ? "…" : "") + "</span></p>";
      }
      h += "<label class='small muted' for='g-com'>" + esc(fill(U.part_comment, {part: p.part})) + " <kbd>c</kbd></label>" +
        "<textarea id='g-com' rows='2'>" + esc(p.comment || "") + "</textarea>" +
        (bank.length ? "<div class='bank small'><span class='muted'>" + esc(U.comment_bank) + "</span> " + bank.map(function (t) {
          return "<button type='button' class='chipbtn' data-text='" + esc(t) + "'>" + esc(t.length > 60 ? t.slice(0, 57) + "…" : t) + "</button>";
        }).join("") + "</div>" : "") +
        "<details open><summary>" + esc(U.show_code) + "</summary><div id='g-code'><i class='muted'>…</i></div></details>" +
        "</section>";
      return h;
    }

    function render() {
      all = S.students();
      var items = queue();
      if (state.part) {  // from a link to one part of a student
        var k0 = items.findIndex(function (x) { return x.p.part === state.part; });
        if (k0 < 0) { state.filter = "all"; items = queue(); k0 = items.findIndex(function (x) { return x.p.part === state.part; }); }
        state.i = Math.max(k0, 0);
        state.part = null;
      }
      if (state.i >= items.length) state.i = Math.max(0, items.length - 1);
      var done = 0, total = 0;
      (state.mode === "question" ? all.map(function (s) { var f = findSub(s, state.key); return f && f.b; })
        : (all.filter(function (x) { return x.id === state.student; })[0] || {parts: []}).parts.reduce(function (a, p) {
          return a.concat(p.subs); }, [])).forEach(function (b) {
        if (!b) return;
        if (b.flags.length || b.status === "pending" || b.reviewed) { total++; if (!needsReview(b)) done++; }
      });
      var h = toolbar() + "<p class='muted small'>" + esc(fill(U.done, {done: done, total: total})) +
        "<progress max='" + (total || 1) + "' value='" + done + "'></progress></p>";
      if (!items.length) {
        h += "<p>" + esc(U.nothing) + "</p>";
      } else {
        h += "<div class='strip'>" + items.map(function (it, k) {
          return "<button type='button' class='chip " + S.outcome(it.b) + (k === state.i ? " cur" : "") +
            (needsReview(it.b) ? " flagged" : "") + "' data-i='" + k + "' data-tip='" +
            esc((it.s.name || it.s.id) + " · " + it.b.label) + "'>" + g(it.b.earned) + "</button>";
        }).join("") + "</div>" + card(items[state.i], items);
      }
      h += "<p class='muted small'>" + esc(U.grade_keys) + "</p>";
      root.innerHTML = h;
      writeHash();
      bind(items);
      S.typeset(root);
      var it = items[state.i];
      if (it) S.loadDetail(it.s.id, function (d) {
        var el = $("#g-code");
        if (el) { el.innerHTML = S.sagebrushLink(d, it.p.part) + ((d.sections || {})[it.p.part] || "<i class='muted'>—</i>"); S.typeset(el); }
      });
    }

    function save(it, score, reviewed) {
      if (!S.askReviewer()) return Promise.resolve();
      sticky[it.s.id + "|" + it.b.key] = 1;
      return store.edit({type: "subpart", student: it.s.id, key: it.b.key, score: score, reviewed: reviewed,
                         auto_score: it.b.points ? it.b.auto_earned / it.b.points : 0}).then(render);
    }
    function saveComment(it, text) {
      if (!S.askReviewer()) return Promise.resolve();
      sticky[it.s.id + "|" + it.b.key] = 1;
      return store.edit({type: "comment", student: it.s.id, part: it.p.part, text: text}).then(render);
    }
    function currentScore(it) {
      var r = it.b.review;
      return r && r.score !== null && r.score !== undefined ? r.score : null;
    }
    function parsePoints(txt, max) {
      var t = String(txt).trim().replace(",", ".");
      if (t === "") return {score: null};
      var v;
      if (/%$/.test(t)) v = parseFloat(t) / 100 * max;
      else v = parseFloat(t);
      if (isNaN(v)) return {error: U.not_a_number};
      if (v < -1e-9 || v > max + 1e-9) return {error: fill(U.out_of_range, {max: g(max)})};
      return {score: max ? Math.min(Math.max(v / max, 0), 1) : 0};
    }
    /* Move by d items. Reviewed items leave the queue when we move on, so we aim at the item, not the index. */
    function go(d) {
      var items = queue();
      var target = items[Math.min(Math.max(state.i + d, 0), Math.max(items.length - 1, 0))];
      sticky = {};
      if (target) sticky[target.s.id + "|" + target.b.key] = 1;
      state.i = target ? Math.max(0, queue().findIndex(function (x) {
        return x.s.id === target.s.id && x.b.key === target.b.key; })) : 0;
      render();
    }
    /* The next (d = 1) or previous (d = -1) question or student that has something in the current filter. */
    function step(d) {
      var field = state.mode === "question" ? "key" : "student";
      var ids = state.mode === "question" ? subs.map(function (b) { return b.key; }) : all.map(function (s) { return s.id; });
      var saved = state[field];
      for (var k = ids.indexOf(saved) + d; k >= 0 && k < ids.length; k += d) {
        state[field] = ids[k];
        if (queue().length) { state.i = 0; sticky = {}; render(); return; }
      }
      state[field] = saved;
      S.setMessage(U[state.mode === "question" ? "no_more_questions" : "no_more_students"]);
    }
    function act(name, it, items) {
      if (name === "auto") return save(it, null, true).then(function () { go(1); });
      if (name === "zero") return save(it, 0, true);
      if (name === "half") return save(it, 0.5, true);
      if (name === "full") return save(it, 1, true);
      if (name === "rev") return save(it, currentScore(it), !it.b.reviewed);
      if (name === "same") {
        if (!S.askReviewer()) return;
        var r = it.b.review || {};
        var others = sameAnswer(it);
        var chain = Promise.resolve();
        others.forEach(function (o) {
          var f = findSub(o, it.b.key);
          sticky[o.id + "|" + it.b.key] = 1;
          chain = chain.then(function () {
            return store.edit({type: "subpart", student: o.id, key: it.b.key, score: r.score === undefined ? null : r.score,
                               reviewed: !!r.reviewed, auto_score: f.b.points ? f.b.auto_earned / f.b.points : 0});
          });
        });
        return chain.then(function () { S.setMessage(fill(U.applied_identical, {n: others.length})); render(); });
      }
    }

    function bind(items) {
      var it = items[state.i];
      root.querySelectorAll("input[name=mode]").forEach(function (el) {
        el.onchange = function () {
          state.mode = el.value; state.i = 0; sticky = {};
          if (state.mode === "student" && !state.student && all.length) state.student = all[0].id;
          render();
        };
      });
      var el;
      if ((el = $("#g-key"))) el.onchange = function () { state.key = this.value; state.i = 0; sticky = {}; render(); };
      if ((el = $("#g-student"))) el.onchange = function () { state.student = this.value; state.i = 0; sticky = {}; render(); };
      $("#g-prev").onclick = function () { step(-1); };
      $("#g-next").onclick = function () { step(1); };
      $("#g-filter").onchange = function () { state.filter = this.value; state.i = 0; sticky = {}; render(); };
      $("#g-flag").onchange = function () { state.flag = this.value; state.i = 0; sticky = {}; render(); };
      root.querySelectorAll(".strip button").forEach(function (b) {
        b.onclick = function () { state.i = +b.getAttribute("data-i"); render(); };
      });
      document.onkeydown = function (e) {
        if (e.ctrlKey || e.metaKey || e.altKey || e.target.closest("input, textarea, select")) return;
        if (e.key === "n") step(1);
        else if (e.key === "p") step(-1);
      };
      if (!it) return;
      root.querySelectorAll("button[data-act]").forEach(function (b) {
        b.onclick = function () { act(b.getAttribute("data-act"), it, items); };
      });
      $("#g-rev").onchange = function () { act("rev", it, items); };
      var pts = $("#g-pts");
      var committed = null;  // Enter commits; the blur that follows the re-render must not commit again
      function commitPoints(next) {
        if (committed === pts.value && !next) return Promise.resolve(true);
        committed = pts.value;
        var r = parsePoints(pts.value, it.b.points);
        if (r.error) { $("#g-err").textContent = r.error; return Promise.resolve(false); }
        var same = r.score === currentScore(it) && it.b.reviewed;
        return (same ? Promise.resolve() : save(it, r.score, true)).then(function () { if (next) go(1); return true; });
      }
      pts.onkeydown = function (e) { if (e.key === "Enter") { e.preventDefault(); commitPoints(true); } };
      pts.onchange = function () { commitPoints(false); };
      var com = $("#g-com");
      var comSaved = com.value;
      com.onchange = function () { if (com.value !== comSaved) { comSaved = com.value; saveComment(it, com.value); } };
      root.querySelectorAll(".bank button").forEach(function (b) {
        b.onclick = function () { com.value = comSaved = b.getAttribute("data-text"); saveComment(it, com.value); };
      });
      document.onkeydown = function (e) {
        if (e.ctrlKey || e.metaKey || e.altKey) return;
        if (e.target.closest("input, textarea, select")) {
          if (e.key === "Escape") e.target.blur();
          return;
        }
        var k = e.key;
        if (k === "j" || k === "ArrowRight") go(1);
        else if (k === "k" || k === "ArrowLeft") go(-1);
        else if (k === "a") act("auto", it, items);
        else if (k === "0") act("zero", it, items);
        else if (k === "h") act("half", it, items);
        else if (k === "f") act("full", it, items);
        else if (k === "r") act("rev", it, items);
        else if (k === "e") { e.preventDefault(); pts.focus(); pts.select(); }
        else if (k === "c") { e.preventDefault(); com.focus(); }
        else if (k === "u") store.undo().then(render);
        else if (k === "n") step(1);
        else if (k === "p") step(-1);
      };
    }

    readHash();
    window.cellmarkRerender = render;
    var lastHash = location.hash;
    window.addEventListener("hashchange", function () {  // a link to another queue on this same page
      if (location.hash === lastHash) return;
      readHash();
      sticky = {};
      render();
    });
    var origWrite = writeHash;
    writeHash = function () { origWrite(); lastHash = location.hash; };
    render();
  };
})();
