"""stats.html: distribution of totals, results per part and per exercise, and per value of each parameter."""
import math
import statistics

from .render import esc

OUTCOMES = ["correct", "partial", "wrong", "blank", "pending"]


def outcome(p):
    """Outcome of a part (or subpart) by the points obtained."""
    st, pts, e = p["status"], p["points"], p["earned"]
    if st == "pending":
        return "pending"
    if st in ("blank", "undefined", "missing"):
        return "blank"
    if pts and e >= pts - 1e-9:
        return "correct"
    return "partial" if e > 0 else "wrong"


def fmt(x, d=2):
    return f"{x:.{d}f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "–"


def tile(value, label):
    return f"<div class='tile'><div class='v'>{value}</div><div class='k'>{esc(label)}</div></div>"


def headline_tiles(cfg, U, summary, class_size=None, full=True):
    n = len(summary)
    totals = [t for _, _, t, _ in summary]
    maxtot, pass_mark = cfg.max_total, cfg.pass_mark
    prov = sum(1 for s in summary if s[3])
    revised = sum(1 for _, parts, _, _ in summary for p in parts if p["status"] == "revised")
    passed = sum(1 for t in totals if t >= pass_mark - 1e-9)
    out = [tile(f"{n}" + (f" / {class_size}" if class_size else ""), U["of_class"] if class_size else U["submissions"]),
           tile(f"{statistics.mean(totals):.2f}", U["mean"].format(max=fmt(maxtot))),
           tile(f"{passed} ({pct(passed, n)})", U["passed"].format(mark=fmt(pass_mark)))]
    if full:
        sd = statistics.stdev(totals) if n > 1 else 0.0
        q = statistics.quantiles(totals, n=4, method="inclusive") if n > 1 else [totals[0]] * 3
        with_err = sum(1 for res, _, _, _ in summary if res.get("n_cell_errors"))
        flagged = sum(1 for res, _, _, _ in summary if res.get("flags"))
        out += [tile(f"{statistics.median(totals):.2f}", U["median"]), tile(f"{sd:.2f}", U["sd"]),
                tile(f"{fmt(min(totals))} – {fmt(max(totals))}", U["min_max"]),
                tile(f"{q[0]:.2f} – {q[2]:.2f}", U["quartiles"]),
                tile(f"{with_err} / {flagged}", U["errors_flags"])]
    out += [tile(f"{prov}", U["provisional"]), tile(f"{revised}", U["revised"])]
    return "<div class='tiles'>" + "".join(out) + "</div>"


def histogram_svg(U, totals, maxtot, pass_mark):
    nb = max(1, int(math.ceil(maxtot)))
    w = maxtot / nb
    counts = [0] * nb
    for t in totals:
        counts[min(int(t / w), nb - 1)] += 1
    W, H, ml, mr, mt, mb = 640, 250, 36, 10, 18, 30
    pw, ph = W - ml - mr, H - mt - mb
    top = max(counts) or 1
    step = max(1, math.ceil(top / 5))
    ymax = step * math.ceil(top / step)

    def y(v):
        return mt + ph - ph * v / ymax
    bw = pw / nb
    out = [f"<svg class='chart' viewBox='0 0 {W} {H}' role='img' aria-label='{esc(U['distribution'])}'>"]
    for v in range(0, ymax + 1, step):
        out.append(f"<line class='grid' x1='{ml}' x2='{W - mr}' y1='{y(v):.1f}' y2='{y(v):.1f}'/>"
                   f"<text x='{ml - 6}' y='{y(v) + 4:.1f}' text-anchor='end'>{v}</text>")
    for i, c in enumerate(counts):
        lo, hi = i * w, (i + 1) * w
        x0, x1 = ml + i * bw + 3, ml + (i + 1) * bw - 3
        label = f"[{fmt(lo)}, {fmt(hi)}{']' if i == nb - 1 else ')'}"
        out.append(f"<text x='{(x0 + x1) / 2:.1f}' y='{H - 10}' text-anchor='middle'>{fmt(lo)}–{fmt(hi)}</text>")
        if c:
            yt, yb = y(c), y(0)
            r = min(4, (yb - yt) / 2)
            out.append(f"<path class='bar' data-tip='{label}: {c} ({pct(c, len(totals))})' "
                       f"d='M{x0:.1f},{yb:.1f} V{yt + r:.1f} Q{x0:.1f},{yt:.1f} {x0 + r:.1f},{yt:.1f} "
                       f"H{x1 - r:.1f} Q{x1:.1f},{yt:.1f} {x1:.1f},{yt + r:.1f} V{yb:.1f} Z'/>"
                       f"<text class='val' x='{(x0 + x1) / 2:.1f}' y='{yt - 5:.1f}' text-anchor='middle'>{c}</text>")
    xp = ml + pw * pass_mark / maxtot if maxtot else ml
    out.append(f"<line class='axis' x1='{ml}' x2='{W - mr}' y1='{y(0):.1f}' y2='{y(0):.1f}'/>"
               f"<line x1='{xp:.1f}' x2='{xp:.1f}' y1='{mt - 6}' y2='{y(0):.1f}' stroke='var(--ink2)' "
               f"stroke-dasharray='4 3'/><text x='{xp + 4:.1f}' y='{mt - 2}'>"
               f"{esc(U['pass_line'].format(mark=fmt(pass_mark)))}</text></svg>")
    return "".join(out), counts, w


def outcomes_svg(U, part_stats):
    W, rowh, ml, mr = 640, 30, 44, 10
    H = rowh * len(part_stats) + 6
    pw = W - ml - mr
    out = [f"<svg class='chart' viewBox='0 0 {W} {H}' role='img' aria-label='{esc(U['per_part'])}'>"]
    for i, ps in enumerate(part_stats):
        yy = 4 + i * rowh
        out.append(f"<text x='{ml - 8}' y='{yy + 15}' text-anchor='end' class='val'>{esc(ps['part'])}</text>")
        segs = [(k, ps["outcomes"][k]) for k in OUTCOMES if ps["outcomes"][k]]
        x = ml
        for j, (k, c) in enumerate(segs):
            sw = pw * c / ps["n"]
            gap = 2 if j < len(segs) - 1 else 0
            r = 4 if j in (0, len(segs) - 1) else 0
            out.append(f"<rect x='{x:.1f}' y='{yy}' width='{max(sw - gap, 1):.1f}' height='20' rx='{r}' "
                       f"fill='var(--o-{k})' data-tip='{esc(ps['part'])} · {esc(U['outcome_' + k])}: {c} "
                       f"({pct(c, ps['n'])})'/>")
            x += sw
    out.append("</svg>")
    legend = "<div class='legend'>" + "".join(
        f"<span><span class='sw' style='background:var(--o-{k})'></span>{esc(U['outcome_' + k])}</span>"
        for k in OUTCOMES) + "</div>"
    return legend + "".join(out)


def mean_pct_svg(U, part_stats):
    W, rowh, ml, mr = 640, 26, 44, 60
    H = rowh * len(part_stats) + 6
    pw = W - ml - mr
    out = [f"<svg class='chart' viewBox='0 0 {W} {H}' role='img' aria-label='{esc(U['mean_per_part'])}'>"]
    for v in (0, 25, 50, 75, 100):
        xx = ml + pw * v / 100
        out.append(f"<line class='grid' x1='{xx:.1f}' x2='{xx:.1f}' y1='0' y2='{H}'/>")
    for i, ps in enumerate(part_stats):
        yy = 4 + i * rowh
        bw = pw * ps["mean_frac"]
        out.append(f"<text x='{ml - 8}' y='{yy + 13}' text-anchor='end' class='val'>{esc(ps['part'])}</text>")
        if bw > 0:
            r = min(4, bw / 2)
            out.append(f"<path class='bar' data-tip='{esc(ps['part'])}: {fmt(ps['mean'])} / {fmt(ps['points'])} "
                       f"({100 * ps['mean_frac']:.0f}%)' d='M{ml},{yy} H{ml + bw - r:.1f} "
                       f"Q{ml + bw:.1f},{yy} {ml + bw:.1f},{yy + r:.1f} V{yy + 16 - r:.1f} "
                       f"Q{ml + bw:.1f},{yy + 16} {ml + bw - r:.1f},{yy + 16} H{ml} Z'/>")
        out.append(f"<text x='{ml + bw + 6:.1f}' y='{yy + 13}'>{100 * ps['mean_frac']:.0f}%</text>")
    out.append("</svg>")
    return "".join(out)


def build_stats(cfg, cat, summary, class_size, head, tail):
    U = cat["ui"]
    n = len(summary)
    h = [head(f"{U['stats']} — {cfg.get('title') or cfg['exam_id']}"),
         f"<nav class='top'><a href='index.html'>{esc(U['back'])}</a></nav>",
         f"<h1>{esc(U['stats'])} — {esc(cfg.get('title') or cfg['exam_id'])}</h1>"]
    if not n:
        return "".join(h) + f"<p>{esc(U['no_results'])}</p>" + tail()
    totals = [t for _, _, t, _ in summary]
    h.append(headline_tiles(cfg, U, summary, class_size))
    prov = sum(1 for s in summary if s[3])
    if prov:
        h.append(f"<p class='muted'>{esc(U['pending_note'].format(n=prov))}</p>")
    hist, counts, w = histogram_svg(U, totals, cfg.max_total, cfg.pass_mark)
    h.append(f"<h2>{esc(U['distribution'])}</h2>" + hist)
    h.append(f"<details><summary>{esc(U['table'])}</summary><table><tr><th class='l'>{esc(U['interval'])}</th>"
             f"<th>{esc(U['students'])}</th><th>%</th></tr>"
             + "".join(f"<tr><td class='l'>{fmt(i * w)}–{fmt((i + 1) * w)}</td><td>{c}</td><td>{pct(c, n)}</td></tr>"
                       for i, c in enumerate(counts)) + "</table></details>")
    parts = list(cfg["parts"])
    part_stats = []
    for i, part in enumerate(parts):
        rows = [s[1][i] for s in summary]
        oc = {k: 0 for k in OUTCOMES}
        for r in rows:
            oc[outcome(r)] += 1
        pts = float(cfg["parts"][part]["points"])
        mean = statistics.mean(r["earned"] for r in rows)
        part_stats.append({"part": part, "n": n, "points": pts, "mean": mean, "mean_frac": mean / pts if pts else 0,
                           "outcomes": oc, "own": sum(1 for r in rows if any(s["status"] == "own" for s in r["subs"])),
                           "revised": sum(1 for r in rows if r["status"] == "revised")})
    h.append(f"<h2>{esc(U['per_part'])}</h2>" + outcomes_svg(U, part_stats))
    h.append(f"<h2>{esc(U['mean_per_part'])}</h2>" + mean_pct_svg(U, part_stats))
    h.append(f"<div class='scroll'><table><tr><th class='l'>{esc(U['part'])}</th><th>{esc(U['points'])}</th>"
             f"<th>{esc(U['mean'].split(' (')[0])}</th><th>%</th>"
             + "".join(f"<th>{esc(U['outcome_' + k])}</th>" for k in OUTCOMES)
             + f"<th>{esc(U['carried'])}</th><th>{esc(U['revised_col'])}</th></tr>")
    for ps in part_stats:
        h.append(f"<tr><td class='l'><b>{esc(ps['part'])}</b></td><td>{fmt(ps['points'])}</td><td>{ps['mean']:.2f}</td>"
                 f"<td>{100 * ps['mean_frac']:.0f}%</td>"
                 + "".join(f"<td>{ps['outcomes'][k]}</td>" for k in OUTCOMES)
                 + f"<td>{ps['own']}</td><td>{ps['revised']}</td></tr>")
    h.append(f"</table></div><p class='muted small'>{esc(U['stats_note'])}</p>")
    exs = []
    for p in parts:
        ex = p.rstrip("abcdefghijklmnopqrstuvwxyz") or p
        if ex not in exs:
            exs.append(ex)
    h.append(f"<h2>{esc(U['per_exercise'])}</h2><table><tr><th class='l'>{esc(U['exercise'])}</th>"
             f"<th>{esc(U['points'])}</th><th>{esc(U['mean'].split(' (')[0])}</th><th>%</th></tr>")
    for ex in exs:
        idx = [i for i, p in enumerate(parts) if (p.rstrip("abcdefghijklmnopqrstuvwxyz") or p) == ex]
        mx = sum(float(cfg["parts"][parts[i]]["points"]) for i in idx)
        m = statistics.mean(sum(s[1][i]["earned"] for i in idx) for s in summary)
        h.append(f"<tr><td class='l'>{esc(ex)}</td><td>{fmt(mx)}</td><td>{m:.2f}</td><td>{pct(m, mx)}</td></tr>")
    h.append("</table>")
    keys = sorted({k for res, _, _, _ in summary for k in (res.get("params") or {})})
    for key in keys:
        groups = {}
        for res, _, t, _ in summary:
            v = (res.get("params") or {}).get(key)
            if isinstance(v, (str, int, float, bool)) or v is None:
                groups.setdefault(v, []).append(t)
        if not groups or len(groups) > 20:
            continue
        h.append(f"<h2>{esc(U['per_param'].format(param=key))}</h2><p class='muted small'>"
                 f"{esc(U['per_param_note'])}</p><table><tr><th class='l'>{esc(key)}</th>"
                 f"<th>{esc(U['students'])}</th><th>{esc(U['mean'].split(' (')[0])}</th></tr>")
        for v in sorted(groups, key=lambda x: (x is None, not isinstance(x, (int, float)),
                                               x if isinstance(x, (int, float)) else str(x))):
            h.append(f"<tr><td class='l'>{esc(v)}</td><td>{len(groups[v])}</td>"
                     f"<td>{statistics.mean(groups[v]):.2f}</td></tr>")
        h.append("</table>")
    return "".join(h) + tail()
