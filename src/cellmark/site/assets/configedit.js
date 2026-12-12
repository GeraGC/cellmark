/* cellmark configuration editor (config.html): a form over config.json, for people who'd rather not edit JSON.
   It edits the file's own content (data/config.js): empty fields mean "use the default" (shown as placeholders),
   keys it doesn't show are kept. Under `cellmark serve` it saves (the server checks it first); otherwise it
   downloads the new config.json. */
(function () {
  "use strict";
  window.cellmarkConfig = function () {
    var S = window.cellmarkSite, C = window.CELLMARK, U = C.exam.ui, D = C.config;
    var esc = S.esc, $ = S.$;
    var raw = JSON.parse(JSON.stringify(D.raw));
    var root = $("#app");
    var msg = "";

    function get(obj, path) {
      return path.split(".").reduce(function (o, k) { return o && typeof o === "object" ? o[k] : undefined; }, obj);
    }
    function set(path, value) {
      var keys = path.split("."), o = raw;
      for (var i = 0; i < keys.length - 1; i++) {
        if (typeof o[keys[i]] !== "object" || o[keys[i]] === null) o[keys[i]] = {};
        o = o[keys[i]];
      }
      if (value === undefined) delete o[keys[keys.length - 1]]; else o[keys[keys.length - 1]] = value;
    }
    function describe(path) {
      var node = D.schema;
      path.split(".").forEach(function (k) { node = node && node.properties ? node.properties[k] : null; });
      return (node && node.description) || "";
    }
    function label(path) {
      var k = path.split(".").pop().replace(/_/g, " ");
      return k.charAt(0).toUpperCase() + k.slice(1);
    }
    function shown(v) { return v === undefined || v === null ? "" : (typeof v === "object" ? JSON.stringify(v) : String(v)); }

    /* one field: type text | number | bool | select:a,b | kernel | libs */
    function field(path, type) {
      var v = get(raw, path), def = get(D.defaults, path), id = "f-" + path.replace(/\./g, "-");
      var h = "<div class='cfield'><label for='" + id + "'>" + esc(label(path)) + "</label>";
      if (type && type.indexOf("select:") === 0) {
        var opts = type.slice(7).split(",");
        h += "<select id='" + id + "' data-path='" + path + "' data-type='text'><option value=''>" +
          esc(U.cfg_default) + (def !== undefined && def !== null ? " (" + esc(shown(def)) + ")" : "") + "</option>" +
          opts.map(function (o) { return "<option" + (v === o ? " selected" : "") + ">" + esc(o) + "</option>"; }).join("") +
          "</select>";
      } else if (type === "kernel") {
        h += "<input id='" + id + "' list='kernels' data-path='" + path + "' data-type='text' value='" + esc(shown(v)) +
          "' placeholder='" + esc(shown(def)) + "'><datalist id='kernels'>" + (D.kernels || []).map(function (k) {
            return "<option value='" + esc(k.name) + "'>" + esc(k.display_name + " (" + k.language + ")") + "</option>"; }).join("") +
          "</datalist>";
      } else if (type === "bool") {
        h += "<span><input type='checkbox' id='" + id + "' data-path='" + path + "' data-type='bool'" + (v === true ? " checked" : "") +
          "> <span class='muted small'>(" + esc(U.cfg_default) + ": " + esc(shown(def)) + ")</span></span>";
      } else if (type === "libs") {
        var libs = v || [];
        h += "<span>" + ["numpy", "sage"].map(function (l) {
          return "<label class='inl'><input type='checkbox' data-lib='" + l + "'" + (libs.indexOf(l) >= 0 ? " checked" : "") +
            "> " + l + "</label>"; }).join(" ") + " <span class='muted small'>(" + esc(U.cfg_libs_default) + ")</span></span>";
      } else {
        h += "<input id='" + id + "' data-path='" + path + "' data-type='" + (type || "text") + "' value='" + esc(shown(v)) +
          "' placeholder='" + esc(shown(def)) + "'" + (type === "number" ? " inputmode='decimal'" : "") + ">";
      }
      var d = describe(path);
      return h + (d ? "<div class='muted small'>" + esc(d) + "</div>" : "") + "</div>";
    }
    function group(title, fields, open) {
      return "<details class='cgroup'" + (open ? " open" : "") + "><summary>" + esc(title) + "</summary>" +
        fields.map(function (f) { return field(f[0], f[1]); }).join("") + "</details>";
    }

    /* ---------------------------------------------------------------- parts */
    function subEntries(pc) {
      var subs = pc.subparts || {"_": pc.label || ""};
      return Object.keys(subs).map(function (k) {
        var v = subs[k];
        return typeof v === "string" ? {key: k, label: v, weight: 1, manual: false}
          : {key: k, label: v.label || "", weight: v.weight === undefined ? 1 : v.weight, manual: !!v.manual};
      });
    }
    function setSubs(pc, list) {
      var out = {};
      list.forEach(function (s) {
        out[s.key] = (s.weight === 1 && !s.manual) ? s.label : Object.assign({label: s.label},
          s.weight === 1 ? {} : {weight: s.weight}, s.manual ? {manual: true} : {});
      });
      pc.subparts = out;
    }
    function renameKey(obj, from, to) {
      var out = {};
      Object.keys(obj).forEach(function (k) { out[k === from ? to : k] = obj[k]; });
      return out;
    }
    function moveKey(obj, key, d) {
      var keys = Object.keys(obj), i = keys.indexOf(key), j = i + d;
      if (j < 0 || j >= keys.length) return obj;
      keys.splice(i, 1);
      keys.splice(j, 0, key);
      var out = {};
      keys.forEach(function (k) { out[k] = obj[k]; });
      return out;
    }
    function g(x) { return String(Math.round(x * 1000) / 1000); }
    function partsHtml() {
      var parts = raw.parts || {}, total = 0;
      var h = "<details class='cgroup' open><summary>" + esc(U.cfg_parts) + "</summary><p class='muted small'>" +
        esc(U.cfg_parts_help) + "</p>";
      Object.keys(parts).forEach(function (p) {
        var pc = parts[p], subs = subEntries(pc), wsum = subs.reduce(function (a, s) { return a + (+s.weight || 0); }, 0) || 1;
        total += +pc.points || 0;
        h += "<div class='cpart' data-part='" + esc(p) + "'><div class='crow'>" +
          "<input class='pkey' value='" + esc(p) + "' size='5' title='" + esc(U.cfg_part_key) + "'>" +
          "<label>" + esc(U.points) + " <input class='ppts' value='" + esc(shown(pc.points)) + "' size='5' inputmode='decimal'></label>" +
          "<label class='inl'><input type='checkbox' class='pman'" + (pc.manual ? " checked" : "") + "> " + esc(U.cfg_manual) + "</label>" +
          "<span class='spacer'></span><button type='button' data-pact='up'>↑</button><button type='button' data-pact='down'>↓</button>" +
          "<button type='button' data-pact='del'>✕</button></div><table class='csubs'><tr><th class='l'>" + esc(U.subpart) +
          "</th><th class='l'>" + esc(U.cfg_label) + "</th><th>" + esc(U.cfg_weight) + "</th><th>" + esc(U.points) + "</th><th>" +
          esc(U.cfg_manual) + "</th><th></th></tr>" + subs.map(function (s, i) {
            return "<tr data-i='" + i + "'><td class='l'><input class='skey' value='" + esc(s.key) + "' size='14'></td>" +
              "<td class='l'><input class='slabel' value='" + esc(s.label) + "' size='34'></td>" +
              "<td><input class='sweight' value='" + esc(shown(s.weight)) + "' size='4' inputmode='decimal'></td>" +
              "<td>" + g((+pc.points || 0) * (+s.weight || 0) / wsum) + "</td>" +
              "<td><input type='checkbox' class='sman'" + (s.manual ? " checked" : "") + "></td>" +
              "<td><button type='button' data-sact='up'>↑</button><button type='button' data-sact='down'>↓</button>" +
              "<button type='button' data-sact='del'>✕</button></td></tr>";
          }).join("") + "</table><button type='button' data-pact='addsub'>+ " + esc(U.subpart) + "</button></div>";
      });
      h += "<p><button type='button' id='addpart'>+ " + esc(U.part) + "</button> <b>" + esc(U.total) + ": " + g(total) +
        "</b></p></details>";
      return h;
    }

    function flagsHtml() {
      var flags = raw.flags || {};
      return "<details class='cgroup'><summary>" + esc(U.cfg_flags) + "</summary><p class='muted small'>" + esc(U.cfg_flags_help) +
        "</p><table class='cflags'>" + Object.keys(flags).map(function (k) {
          return "<tr data-flag='" + esc(k) + "'><td><input class='fkey' value='" + esc(k) + "' size='16'></td><td>" +
            "<input class='fdesc' value='" + esc(flags[k]) + "' size='70'></td><td><button type='button' data-fact='del'>✕</button></td></tr>";
        }).join("") + "</table><button type='button' id='addflag'>+ " + esc(U.cfg_flag) + "</button></details>";
    }

    function render() {
      var h = "<nav class='top'><a href='index.html'>" + esc(U.back) + "</a></nav><h1>" + esc(U.cfg_title) + "</h1>" +
        "<p class='muted'>" + esc(U.cfg_intro) + "</p>" +
        group(U.cfg_general, [["title"], ["exam_id"], ["language", "select:en,ca"], ["template"]], true) +
        partsHtml() +
        group(U.cfg_kernel, [["kernel.name", "kernel"], ["kernel.display_name"], ["kernel.language", "select:python,sage"]]) +
        group(U.cfg_students, [["students.id_var"], ["students.name_vars.first_name"], ["students.name_vars.last_name"],
                               ["students.id_pattern"]]) +
        group(U.cfg_submissions, [["intake.mode", "select:plain,moodle"], ["intake.filename_pattern"], ["intake.moodle_fullname"],
                                  ["class_list.file"], ["class_list.columns.id"], ["class_list.columns.first_name"],
                                  ["class_list.columns.last_name"]]) +
        group(U.cfg_grading, [["grader.file"], ["grader.libs", "libs"], ["run.cell_timeout", "number"],
                              ["run.parallel_kernels", "number"], ["marking.carry_forward_fraction", "number"],
                              ["marking.pass_mark", "number"]]) +
        flagsHtml() +
        group(U.cfg_site, [["site.jupyter_url"], ["site.jupyter_root"], ["site.sagebrush", "bool"], ["site.sagebrush_url"]]) +
        group(U.cfg_advanced, [["structure.exercise_pattern"], ["structure.part_pattern"], ["structure.statement_skip_pattern"],
                               ["structure.answer_prefix"], ["test.solutions"], ["test.solutions_id"], ["test.blank_id"],
                               ["test.submissions"], ["test.expected"]]) +
        "<div class='savebar'><button type='button' id='cfg-save'><b>" + esc(C.serverMode ? U.cfg_save : U.cfg_download) +
        "</b></button><span class='msg'>" + esc(msg) + "</span></div>" +
        "<details><summary>config.json</summary><pre id='cfg-json'></pre></details>" +
        (C.serverMode ? "" : "<p class='muted small'>" + esc(U.cfg_static_note) + "</p>");
      var open = {}, focus = focusKey(document.activeElement);
      root.querySelectorAll("details.cgroup").forEach(function (d, i) { open[i] = d.open; });
      root.innerHTML = h;
      if (focus) { var f = findFocus(focus); if (f) f.focus(); }
      root.querySelectorAll("details.cgroup").forEach(function (d, i) { if (i in open) d.open = open[i]; });
      $("#cfg-json").textContent = JSON.stringify(raw, null, 2);
      bind();
    }

    /* keep the keyboard focus across re-renders (fields commit on change, i.e. when leaving them) */
    function focusKey(el) {
      if (!el || !root.contains(el)) return null;
      if (el.getAttribute("data-path")) return ["path", el.getAttribute("data-path")];
      var box = el.closest(".cpart"), tr = el.closest("tr[data-i]"), cls = (el.className || "").split(" ")[0];
      if (box && cls) return ["part", box.getAttribute("data-part"), tr ? tr.getAttribute("data-i") : "", cls];
      return null;
    }
    function findFocus(k) {
      if (k[0] === "path") return root.querySelector("[data-path='" + k[1] + "']");
      var box = Array.prototype.filter.call(root.querySelectorAll(".cpart"), function (b) {
        return b.getAttribute("data-part") === k[1]; })[0];
      if (!box) return null;
      var scope = k[2] !== "" ? box.querySelector("tr[data-i='" + k[2] + "']") : box;
      return scope ? scope.querySelector("." + k[3]) : null;
    }
    function num(v) { var x = parseFloat(String(v).replace(",", ".")); return isNaN(x) ? undefined : x; }
    function bind() {
      root.querySelectorAll("[data-path]").forEach(function (el) {
        el.onchange = function () {
          var t = el.getAttribute("data-type"), v = el.value.trim();
          if (t === "bool") set(el.getAttribute("data-path"), el.checked ? true : undefined);
          else set(el.getAttribute("data-path"), v === "" ? undefined : (t === "number" ? num(v) : v));
          render();
        };
      });
      root.querySelectorAll("[data-lib]").forEach(function (el) {
        el.onchange = function () {
          var libs = Array.prototype.filter.call(root.querySelectorAll("[data-lib]"), function (x) { return x.checked; })
            .map(function (x) { return x.getAttribute("data-lib"); });
          set("grader.libs", libs.length ? libs : undefined);
          render();
        };
      });
      root.querySelectorAll(".cpart").forEach(function (box) {
        var p = box.getAttribute("data-part"), pc = raw.parts[p];
        box.querySelector(".pkey").onchange = function () {
          var to = this.value.trim();
          if (to && to !== p && !raw.parts[to]) raw.parts = renameKey(raw.parts, p, to);
          render();
        };
        box.querySelector(".ppts").onchange = function () { pc.points = num(this.value) || 0; render(); };
        box.querySelector(".pman").onchange = function () { if (this.checked) pc.manual = true; else delete pc.manual; render(); };
        box.querySelectorAll("[data-pact]").forEach(function (b) {
          b.onclick = function () {
            var a = b.getAttribute("data-pact");
            if (a === "up" || a === "down") raw.parts = moveKey(raw.parts, p, a === "up" ? -1 : 1);
            if (a === "del" && confirm(U.cfg_confirm_delete + " " + p)) delete raw.parts[p];
            if (a === "addsub") { var l = subEntries(pc); l.push({key: "sub" + (l.length + 1), label: "", weight: 1, manual: false}); setSubs(pc, l); }
            render();
          };
        });
        box.querySelectorAll("tr[data-i]").forEach(function (tr) {
          var i = +tr.getAttribute("data-i");
          function upd(fn) { var l = subEntries(pc); fn(l); setSubs(pc, l); render(); }
          tr.querySelector(".skey").onchange = function () {
            var v = this.value.trim().replace(/\./g, "_");
            upd(function (l) { if (v && !l.some(function (s, j) { return j !== i && s.key === v; })) l[i].key = v; });
          };
          tr.querySelector(".slabel").onchange = function () { var v = this.value; upd(function (l) { l[i].label = v; }); };
          tr.querySelector(".sweight").onchange = function () { var v = num(this.value); upd(function (l) { l[i].weight = v === undefined ? 1 : v; }); };
          tr.querySelector(".sman").onchange = function () { var v = this.checked; upd(function (l) { l[i].manual = v; }); };
          tr.querySelectorAll("[data-sact]").forEach(function (b) {
            b.onclick = function () {
              var a = b.getAttribute("data-sact");
              upd(function (l) {
                if (a === "del" && l.length > 1) l.splice(i, 1);
                if ((a === "up" && i > 0) || (a === "down" && i < l.length - 1)) {
                  var j = a === "up" ? i - 1 : i + 1, t = l[i]; l[i] = l[j]; l[j] = t;
                }
              });
            };
          });
        });
      });
      $("#addpart").onclick = function () {
        raw.parts = raw.parts || {};
        var k = "1a", n = Object.keys(raw.parts).length + 1;
        while (raw.parts[k]) k = "new" + (n++);
        raw.parts[k] = {points: 1, subparts: {answer: ""}};
        render();
      };
      root.querySelectorAll("tr[data-flag]").forEach(function (tr) {
        var k = tr.getAttribute("data-flag");
        tr.querySelector(".fkey").onchange = function () {
          var to = this.value.trim().toUpperCase().replace(/[^A-Z0-9_]/g, "_");
          if (to && !raw.flags[to]) raw.flags = renameKey(raw.flags, k, to);
          render();
        };
        tr.querySelector(".fdesc").onchange = function () { raw.flags[k] = this.value; render(); };
        tr.querySelector("[data-fact]").onclick = function () { delete raw.flags[k]; render(); };
      });
      $("#addflag").onclick = function () {
        raw.flags = raw.flags || {};
        var k = "NEW_FLAG", n = 2;
        while (raw.flags[k]) k = "NEW_FLAG_" + (n++);
        raw.flags[k] = "";
        render();
      };
      $("#cfg-save").onclick = save;
    }

    function save() {
      if (C.serverMode) {
        C.store.server.post("api/config", {config: raw}).then(function (res) {
          msg = res.ok ? U.cfg_saved : S.fill(U.cfg_invalid, {problems: (res.problems || []).join("; ")});
          render();
        }, function (err) { msg = String(err); render(); });
      } else {
        var a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([JSON.stringify(raw, null, 2) + "\n"], {type: "application/json"}));
        a.download = "config.json";
        document.body.appendChild(a);
        a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
        msg = U.cfg_downloaded;
        render();
      }
    }
    render();
  };
})();
