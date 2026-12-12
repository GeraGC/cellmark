/* cellmark site: overview (index.html), student view (student.html?id=...) and chart tooltips.
   Plain browser JavaScript, no build step, no network: the data comes from data/*.js, loaded with <script>
   tags, so the site also works opened from disk (file://) or a shared drive. Everything that comes from
   students is inserted as text (escaped); code HTML is generated and escaped by cellmark. */
(function () {
  "use strict";
  var C = window.CELLMARK || {};
  var E = C.exam || {};
  var U = E.ui || {};
  var R = window.CellmarkReview;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
    });
  }
  function g(x) { return String(Math.round(x * 1000) / 1000); }
  function $(sel, el) { return (el || document).querySelector(sel); }
  function fill(tpl, vals) { return String(tpl).replace(/\{(\w+)\}/g, function (m, k) { return k in vals ? vals[k] : m; }); }

  function typeset(el) {
    if (window.MathJax && window.MathJax.typesetPromise) {
      window.MathJax.typesetPromise([el]).catch(function () {});
    } // otherwise MathJax typesets the whole page when it finishes loading
  }

  /* ------------------------------------------------------------ tooltip for [data-tip] */
  function tooltips() {
    var t = document.createElement("div");
    t.id = "tip";
    document.body.appendChild(t);
    document.addEventListener("mouseover", function (e) {
      var el = e.target.closest ? e.target.closest("[data-tip]") : null;
      if (!el) { t.style.display = "none"; return; }
      t.textContent = el.getAttribute("data-tip");
      t.style.display = "block";
    });
    document.addEventListener("mousemove", function (e) {
      t.style.left = Math.max(4, Math.min(e.clientX + 12, innerWidth - t.offsetWidth - 10)) + "px";
      var y = e.clientY + 14;
      if (y + t.offsetHeight > innerHeight - 4) y = Math.max(4, e.clientY - t.offsetHeight - 10);
      t.style.top = y + "px";
    });
  }

  /* ------------------------------------------------------------ marks helpers */
  function outcome(p) {
    if (p.status === "pending") return "pending";
    if (p.status === "blank" || p.status === "undefined" || p.status === "missing") return "blank";
    if (p.points && p.earned >= p.points - 1e-9) return "correct";
    return p.earned > 0 ? "partial" : "wrong";
  }
  function pendingFlags(s) {
    var n = 0;
    s.parts.forEach(function (p) { p.subs.forEach(function (b) { if (b.flags.length && !b.reviewed) n++; }); });
    return n;
  }
  function flagText(f) {
    var d = (E.flags || {})[f.code];
    return f.code + (f.message ? ": " + f.message : "") + (d && !f.message ? " — " + d : "");
  }
  function statusLabel(st) { return (E.status || {})[st] || st; }
  function partTip(p) {
    var tip = p.part + " · " + statusLabel(p.status) + " · " + g(p.earned) + " / " + g(p.points);
    p.subs.forEach(function (b) {
      b.flags.forEach(function (f) { tip += "\n" + (b.reviewed ? "✓ " : "⚠ ") + b.label + ": " + flagText(f); });
    });
    return tip;
  }
  function chip(p) {
    var flagged = p.subs.some(function (b) { return b.flags.length && !b.reviewed; });
    var rev = p.status === "revised";
    return "<span class='chip " + outcome(p) + (rev ? " rev" : "") + (flagged ? " flagged" : "") +
      "' data-tip='" + esc(partTip(p)) + "'>" + g(p.earned) + (rev ? "<sup>R</sup>" : "") + "</span>";
  }
  function studentHref(s) { return "student.html?id=" + encodeURIComponent(s.id); }

  /* ------------------------------------------------------------ review store: server or this browser */
  function tokenKey() { return "cellmark:token:" + location.host; }
  function connect() {
    if (!/^https?:$/.test(location.protocol)) return Promise.resolve(null);
    var m = /(?:^#|&)token=([^&]+)/.exec(location.hash);
    if (m) {
      localStorage.setItem(tokenKey(), decodeURIComponent(m[1]));
      var rest = location.hash.slice(1).split("&").filter(function (kv) { return kv.indexOf("token=") !== 0; }).join("&");
      history.replaceState(null, "", location.pathname + location.search + (rest ? "#" + rest : ""));
    }
    var token = localStorage.getItem(tokenKey()) || "";
    function call(method, url, body) {
      return fetch(url, {method: method, headers: {"Content-Type": "application/json", "X-Cellmark-Token": token},
                         body: body ? JSON.stringify(body) : undefined, cache: "no-store"})
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
    }
    return call("GET", "api/state").then(function (st) {
      if (st.exam_id !== E.exam_id) return null;
      return {review: st.review, api: {post: function (url, body) { return call("POST", url, body); }}};
    }, function () { return null; });
  }
  function initStore() {
    return connect().then(function (srv) {
      var storage = null;
      try { storage = window.localStorage; } catch (e) { storage = null; }
      C.store = new R.Store({examId: E.exam_id, buildId: E.build_id, base: srv ? srv.review : C.review,
                             storage: storage, server: srv ? srv.api : null});
      C.serverMode = !!srv;
      return C.store;
    });
  }
  function students() {
    var review = C.store ? C.store.review() : C.review;
    return (C.students || []).map(function (s) { return R.remark(s, review); });
  }
  function download(name, obj) {
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 1)], {type: "application/json"}));
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  var saveMsg = "";
  function savebar() {
    var el = $("#savebar"), st = C.store;
    if (!el || !st) return;
    var h = "<div class='savebar " + (C.serverMode ? "server" : (st.pending.length ? "warn" : "")) + "'>";
    if (C.serverMode) {
      h += "<span>" + esc(st.pending.length ? U.server_offline : U.server_saved) + "</span>" +
        "<button type='button' id='sb-rebuild'>" + esc(U.rebuild) + "</button>";
    } else if (st.pending.length) {
      h += "<span>" + esc(fill(U.unsaved, {n: st.pending.length})) + "</span>" +
        "<button type='button' id='sb-export'><b>" + esc(U["export"]) + "</b></button>";
    }
    if (!C.serverMode) h += "<label class='filebtn'>" + esc(U["import"]) + "<input type='file' id='sb-import' accept='.json'></label>";
    h += "<span class='msg'>" + esc(saveMsg) + "</span>" +
      "<span class='reviewer'>" + esc(U.reviewer) + ": <b>" + esc(st.reviewer() || "—") + "</b></span></div>";
    el.innerHTML = h;
    var b;
    if ((b = $("#sb-export"))) b.onclick = function () {
      var stamp = R.now().replace(/[-:]/g, "").replace("T", "-").slice(0, 13);
      download("review-" + E.exam_id + "-" + (st.reviewer() || "anon").replace(/\W+/g, "_") + "-" + stamp + ".json",
               st.exportFile());
    };
    if ((b = $("#sb-import"))) b.onchange = function (e) {
      var f = e.target.files[0];
      if (!f) return;
      var rd = new FileReader();
      rd.onload = function () {
        try { saveMsg = fill(U.imported, {n: st.importFile(JSON.parse(rd.result))}); } catch (err) { saveMsg = String(err.message || err); }
        savebar();
        if (window.cellmarkRerender) window.cellmarkRerender();
      };
      rd.readAsText(f);
    };
    if ((b = $("#sb-rebuild"))) b.onclick = function () {
      saveMsg = U.rebuilding;
      savebar();
      st.server.post("api/rebuild", {}).then(function () { location.reload(); },
        function (err) { saveMsg = String(err); savebar(); });
    };
  }
  function askReviewer() {
    var st = C.store;
    if (st.reviewer()) return true;
    var name = (prompt(U.reviewer_prompt) || "").trim();
    if (name) { st.setReviewer(name); savebar(); }
    return !!name;
  }
  /* experimental "Try in Sagebrush" link (config site.sagebrush): part = null for the whole notebook */
  function sagebrushLink(d, part) {
    var url = d && d.sagebrush && (part ? (d.sagebrush.parts || {})[part] : d.sagebrush.all);
    if (!url) return "";
    return "<a class='sb small' href='" + esc(url) + "' target='_blank' rel='noopener noreferrer' data-tip='" +
      esc(U.sagebrush_tip) + "'>▶ " + esc(part ? U.sagebrush : U.sagebrush_all) + " <span class='muted'>(" +
      esc(U.experimental) + ")</span></a>";
  }

  function loadDetail(sid, cb) {
    C.detail = C.detail || {};
    if (C.detail[sid]) { cb(C.detail[sid]); return; }
    var s = (C.students || []).filter(function (x) { return x.id === sid; })[0];
    if (!s) { cb({}); return; }
    var sc = document.createElement("script");
    sc.src = s.detail;
    sc.onload = function () { cb((window.CELLMARK.detail || {})[sid] || {}); };
    sc.onerror = function () { cb({}); };
    document.head.appendChild(sc);
  }

  /* ------------------------------------------------------------ overview */
  function tilesHtml(students) {
    var n = students.length;
    if (!n) return "";
    var tot = students.map(function (s) { return s.total; });
    var mean = tot.reduce(function (a, b) { return a + b; }, 0) / n;
    var passed = tot.filter(function (t) { return t >= E.pass_mark - 1e-9; }).length;
    var prov = students.filter(function (s) { return s.provisional; }).length;
    var revised = 0;
    students.forEach(function (s) { s.parts.forEach(function (p) { if (p.status === "revised") revised++; }); });
    function tile(v, k) { return "<div class='tile'><div class='v'>" + v + "</div><div class='k'>" + esc(k) + "</div></div>"; }
    return "<div class='tiles'>" + tile(n, U.submissions) + tile(mean.toFixed(2), fill(U.mean, {max: g(E.max_total)})) +
      tile(passed + " (" + Math.round(100 * passed / n) + "%)", fill(U.passed, {mark: g(E.pass_mark)})) +
      tile(prov, U.provisional) + tile(revised, U.revised) + "</div>";
  }

  function pageIndex() {
    var root = $("#app");
    var students = window.cellmarkSite.students();
    if ($("#tiles")) $("#tiles").innerHTML = tilesHtml(students);
    if ($("#pendingflags")) $("#pendingflags").textContent = students.reduce(function (a, s) { return a + pendingFlags(s); }, 0);
    if (!students.length) { root.innerHTML = "<p>" + esc(U.no_results) + "</p>"; return; }
    var sortKey = null, sortDir = 1;
    var cols = [{k: "id", t: U.id, l: true}, {k: "name", t: U.name, l: true}]
      .concat(E.parts.map(function (p, i) { return {k: "p" + i, t: p.part, part: i}; }))
      .concat([{k: "total", t: U.total}, {k: "flags", t: U.pending_flags}, {k: "errors", t: U.cell_errors},
               {k: "sflags", t: U.student_flags, l: true}]);
    root.innerHTML =
      "<div class='controls'><input type='search' id='q' placeholder='" + esc(U.search) + "'>" +
      "<label><input type='checkbox' id='onlyflag'> " + esc(U.only_flagged) + "</label>" +
      "<span class='muted small' id='count'></span></div>" +
      "<div class='scroll'><table class='idx'><thead><tr>" + cols.map(function (c) {
        return "<th data-k='" + c.k + "'" + (c.l ? " class='l'" : "") + ">" + esc(c.t) + "</th>";
      }).join("") + "</tr></thead><tbody></tbody></table></div>";
    function val(s, k) {
      if (k === "id") return s.id;
      if (k === "name") return s.name.toLowerCase();
      if (k === "total") return s.total;
      if (k === "flags") return pendingFlags(s);
      if (k === "errors") return s.n_cell_errors || 0;
      if (k === "sflags") return s.flags.length;
      return s.parts[+k.slice(1)].earned;
    }
    function draw() {
      var q = $("#q").value.trim().toLowerCase(), only = $("#onlyflag").checked;
      var rows = students.filter(function (s) {
        if (only && !pendingFlags(s) && !s.flags.length) return false;
        return !q || s.id.toLowerCase().indexOf(q) >= 0 || s.name.toLowerCase().indexOf(q) >= 0;
      });
      if (sortKey) rows = rows.slice().sort(function (a, b) {
        var x = val(a, sortKey), y = val(b, sortKey);
        return (x < y ? -1 : x > y ? 1 : 0) * sortDir;
      });
      $("#count").textContent = rows.length + " / " + students.length;
      $("tbody", root).innerHTML = rows.map(function (s) {
        var pf = pendingFlags(s);
        return "<tr data-href='" + esc(studentHref(s)) + "'><td class='l'><a href='" + esc(studentHref(s)) + "'>" +
          esc(s.id) + "</a></td><td class='l'>" + esc(s.name) + "</td>" +
          s.parts.map(function (p) { return "<td class='m'>" + chip(p) + "</td>"; }).join("") +
          "<td class='tot'>" + g(s.total) + (s.provisional ? " *" : "") + "</td><td>" + (pf || "") + "</td><td>" +
          (s.n_cell_errors || "") + "</td><td class='flags'>" + esc(s.flags.map(function (f) { return f.code; }).join(" · ")) +
          "</td></tr>";
      }).join("");
    }
    $("thead", root).addEventListener("click", function (e) {
      var th = e.target.closest("th");
      if (!th) return;
      var k = th.getAttribute("data-k");
      sortDir = sortKey === k ? -sortDir : 1;
      sortKey = k;
      draw();
    });
    $("tbody", root).addEventListener("click", function (e) {
      if (e.target.closest("a")) return;
      var tr = e.target.closest("tr");
      if (tr) location.href = tr.getAttribute("data-href");
    });
    $("#q").addEventListener("input", draw);
    $("#onlyflag").addEventListener("change", draw);
    draw();
  }

  /* ------------------------------------------------------------ student view */
  function math(latex, fallback, empty) {
    if (latex) return "\\[" + esc(latex) + "\\]";
    if (fallback) return "<pre>" + esc(fallback) + "</pre>";
    return "<i class='muted'>" + esc(empty || "—") + "</i>";
  }

  function subRow(b) {
    var st = "<span class='badge " + b.status + "'>" + esc(statusLabel(b.status)) + "</span>";
    if (b.status === "revised") st += " <span class='muted small'>(" + esc(U.auto) + ": " + esc(statusLabel(b.auto_status)) + ")</span>";
    var notes = (b.notes || []).map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("");
    var flags = b.flags.map(function (f) {
      var d = (E.flags || {})[f.code];
      return "<li class='" + (b.reviewed ? "ok" : "") + "'" + (d ? " title='" + esc(d) + "'" : "") + ">" +
        (b.reviewed ? "✓ " : "⚠ ") + "<code>" + esc(f.code) + "</code> " + esc(f.message || d || "") + "</li>";
    }).join("");
    var key = math(b.key_latex, null, "—");
    if (b.auto_status === "own" && b.own_key_latex) key += "<div class='muted small'>" + esc(U.own_key) + "</div>" + math(b.own_key_latex);
    return "<tr><td>" + esc(b.label) + (b.reviewed ? " <span class='muted small'>✓ " + esc(U.reviewed) + "</span>" : "") +
      "</td><td>" + st + (notes ? "<ul class='notes'>" + notes + "</ul>" : "") + (flags ? "<ul class='flags'>" + flags + "</ul>" : "") +
      "</td><td class='pts'>" + g(b.earned) + " / " + g(b.points) + (b.status === "revised" ? "<div class='muted small'>" +
      esc(U.auto) + ": " + g(b.auto_earned) + "</div>" : "") + "</td><td class='m'><div>" +
      math(b.student_latex, b.student_repr, "—") + "</div></td><td class='m'><div>" + key + "</div></td></tr>";
  }

  function pageStudent() {
    var root = $("#app");
    var students = window.cellmarkSite.students();
    var id = new URLSearchParams(location.search).get("id");
    var i = students.findIndex(function (s) { return s.id === id; });
    if (i < 0) { root.innerHTML = "<p>" + esc(U.no_results) + "</p>"; return; }
    var s = students[i], prev = students[i - 1], next = students[i + 1];
    document.title = s.name + " (" + s.id + ") — " + (E.title || "");
    var links = ["<a href='" + esc(s.report) + "'>" + esc(U.report) + "</a>"];
    if (s.notebook) links.push("<a href='" + esc(s.notebook) + "' download>" + esc(U.download_nb) + "</a>");
    if (s.submitted) links.push("<a href='" + esc(s.submitted) + "' download>" + esc(U.download_submitted) + "</a>");
    if (s.jupyter) links.push("<a href='" + esc(s.jupyter) + "' target='_blank' rel='noopener'>" + esc(U.open_jupyter) + "</a>");
    if (E.sagebrush) links.push("<span id='sb-all'></span>");
    var h = "<div class='stickybar'><nav class='top'><a href='index.html'>" + esc(U.back) + "</a>" +
      (prev ? "<a href='" + esc(studentHref(prev)) + "'>" + esc(U.prev) + "</a>" : "") +
      (next ? "<a href='" + esc(studentHref(next)) + "'>" + esc(U.next) + "</a>" : "") +
      "<span class='pill'><b>" + esc(s.name || "—") + "</b> · " + esc(s.id) + " · <b>" + g(s.total) + " / " +
      g(E.max_total) + (s.provisional ? " *" : "") + "</b></span>" + links.join("") +
      "</nav><div class='legend'>" + s.parts.map(function (p) {
        return "<a class='partlink' href='#part-" + esc(p.part) + "'><span class='muted small'>" + esc(p.part) +
          "</span>" + chip(p) + "</a>";
      }).join("") + "</div></div>";
    if (s.flags.length) h += "<ul class='flags'>" + s.flags.map(function (f) {
      return "<li>⚠ <code>" + esc(f.code) + "</code> " + esc(f.message) + "</li>"; }).join("") + "</ul>";
    var params = Object.keys(s.params || {});
    if (params.length) h += "<p class='muted small'>" + esc(U.params) + ": " + params.map(function (k) {
      return esc(k) + " = " + esc(JSON.stringify(s.params[k])); }).join(", ") + "</p>";
    var shownEx = {};
    s.parts.forEach(function (p) {
      var ex = p.part.replace(/[a-z]+$/, "");
      if (!shownEx[ex] && E.statements[ex]) {
        shownEx[ex] = 1;
        h += "<details><summary>" + esc(U.exercise) + " " + esc(ex) + " — " + esc(U.statement) + "</summary>" +
          E.statements[ex] + "</details>";
      }
      h += "<section class='part' id='part-" + esc(p.part) + "'><h3>" + esc(U.part) + " " + esc(p.part) + " " + chip(p) +
        " <a class='small' href='#nb-" + esc(p.part) + "' data-nb='1'>" + esc(U.full_notebook) + " ↓</a></h3>";
      if (E.statements[p.part]) h += "<details><summary>" + esc(U.statement) + "</summary>" + E.statements[p.part] + "</details>";
      h += "<div class='scroll'><table class='subs'><colgroup><col class='c-label'><col class='c-status'><col class='c-pts'><col class='c-ans'><col class='c-key'></colgroup><tr><th>" + esc(U.subpart) + "</th><th>" + esc(U.status) + "</th><th>" +
        esc(U.points) + "</th><th>" + esc(U.answer) + "</th><th>" + esc(U.key) + "</th></tr>" +
        p.subs.map(subRow).join("") + "</table></div>";
      if (p.comment) h += "<p class='comment'>" + esc(p.comment) + "</p>";
      h += "<p class='small'><a href='grade.html#s=" + esc(encodeURIComponent(s.id)) + "&p=" + esc(p.part) + "'>" +
        esc(U.grade) + " →</a></p>";
      h += "<details open><summary>" + esc(U.code) + "</summary><div class='code' data-part='" + esc(p.part) +
        "'><i class='muted'>…</i></div></details></section>";
    });
    h += "<details id='fullnb'><summary>" + esc(U.full_notebook) + "</summary><div id='nb'><i class='muted'>…</i></div></details>" +
      "<p class='muted small'>" + esc(U.keys_hint) + "</p>";
    root.innerHTML = h;
    typeset(root);
    root.addEventListener("click", function (e) {
      var a = e.target.closest("a[data-nb]");
      if (a) $("#fullnb").open = true;
    });
    loadDetail(s.id, function (d) {
      Array.prototype.forEach.call(root.querySelectorAll("div.code[data-part]"), function (el) {
        var part = el.getAttribute("data-part");
        el.innerHTML = sagebrushLink(d, part) + (d.sections && d.sections[part] || "<i class='muted'>—</i>");
      });
      if ($("#sb-all")) $("#sb-all").innerHTML = sagebrushLink(d, null);
      $("#nb").innerHTML = d.notebook || "";
      typeset(root);
      if (location.hash) { var t = document.getElementById(location.hash.slice(1)); if (t) t.scrollIntoView(); }
    });
    document.addEventListener("keydown", function (e) {
      if (e.target.closest("input, textarea, select") || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === "j" && next) location.href = studentHref(next);
      if (e.key === "k" && prev) location.href = studentHref(prev);
      if (e.key === "f") {
        for (var j = 1; j <= students.length; j++) {
          var o = students[(i + j) % students.length];
          if (pendingFlags(o)) { location.href = studentHref(o); break; }
        }
      }
    });
  }

  window.cellmarkSite = {esc: esc, g: g, $: $, fill: fill, outcome: outcome, chip: chip, math: math, typeset: typeset,
    flagText: flagText, statusLabel: statusLabel, students: students, savebar: savebar, askReviewer: askReviewer,
    loadDetail: loadDetail, sagebrushLink: sagebrushLink, studentHref: studentHref, setMessage: function (m) { saveMsg = m; savebar(); }};

  document.addEventListener("DOMContentLoaded", function () {
    tooltips();
    var page = document.body.getAttribute("data-page");
    if (page === "stats") return;
    initStore().then(function (st) {
      savebar();
      st.on(function (what, _, res) {
        if (what === "conflict") saveMsg = fill(U.conflict, {what: ((res && res.conflicts) || []).map(function (c) {
          return c.edit.student + " " + (c.edit.key || c.edit.part); }).join(", ")});
        else if (what === "saved" || what === "edit") saveMsg = "";
        savebar();
      });
      if (page === "index") { pageIndex(); window.cellmarkRerender = pageIndex; }
      if (page === "student") { pageStudent(); window.cellmarkRerender = function () { location.reload(); }; }
      if (page === "grade" && window.cellmarkGrade) window.cellmarkGrade();
      if (page === "config" && window.cellmarkConfig) window.cellmarkConfig();
    });
  });

})();
