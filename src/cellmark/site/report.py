"""The student's report: one self-contained HTML page. Never shows reviewer flags."""
from importlib import resources

from .render import esc, markdown, section_code

MATHJAX_CDN = "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js"
_MATHJAX_CONFIG = """<script>window.MathJax={tex:{inlineMath:[['$','$'],['\\\\(','\\\\)']],displayMath:[['$$','$$'],
['\\\\[','\\\\]']],macros:{Bold:['\\\\mathbb{#1}',1],texttt:['\\\\text{#1}',1]}}};</script>"""


def mathjax(assets="assets/"):
    """MathJax tags: the copy bundled in the site (assets/mathjax/, works offline), or the CDN if that copy is
    missing, as for a report opened on its own after being sent to the student."""
    fallback = ("var s=document.createElement('script');s.async=true;s.src='" + MATHJAX_CDN + "';"
                "document.head.appendChild(s);")
    return _MATHJAX_CONFIG + f'\n<script async src="{assets}mathjax/tex-svg.js" onerror="{fallback}"></script>'


MATHJAX = mathjax()


def css():
    return resources.files(__package__).joinpath("assets/cellmark.css").read_text(encoding="utf-8")


def math_block(latex_src, fallback=None, empty="(no answer)"):
    if latex_src:
        return r"\[" + esc(latex_src) + r"\]"
    if fallback:
        return f"<pre>{esc(fallback)}</pre>"
    return f"<i class='muted'>{esc(empty)}</i>"


def report_filename(res):
    """Moodle's feedback upload needs the file to carry the original submission's name."""
    orig = res.get("original_file")
    if orig:
        return orig.rsplit(".", 1)[0] + ".html"
    return f"{res['student_id']}.html"


def _sub_row(s, cat):
    R, status = cat["report"], cat["status"]
    rec = s["rec"]
    notes = []
    if s["status"] == "revised":
        notes.append(R["auto_was"].format(status=status[s["auto_status"]]))
    notes += rec.get("notes", [])
    notes_html = "".join(f"<li>{esc(n)}</li>" for n in notes)
    key = math_block(rec.get("key_latex"), empty="—")
    if s["auto_status"] == "own" and rec.get("own_key_latex"):
        key += f"<div class='muted small'>{esc(R['from_own'])}</div>" + math_block(rec["own_key_latex"])
    return (f"<tr><td>{esc(s['label'])}</td><td><span class='badge {s['status']}'>{esc(status[s['status']])}</span>"
            + (f"<ul class='notes'>{notes_html}</ul>" if notes_html else "") + "</td>"
            f"<td class='pts'>{s['earned']:.3g} / {s['points']:.3g}</td>"
            "<td class='m'><div>" + math_block(rec.get('student_latex'), rec.get('student_repr'), R['no_answer'])
            + "</div></td>"
            f"<td class='m'><div>{key}</div></td></tr>")


def render_report(cfg, cat, res, parts, total, provisional, statements, sections, classify, name):
    R = cat["report"]
    maxtot = sum(p["points"] for p in parts)
    h = [f"<!doctype html><html lang='{esc(cfg['language'])}'><head><meta charset='utf-8'>"
         f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>{esc(R['results'])} {esc(res['student_id'])}</title><style>{css()}</style>"
         + mathjax("../assets/") + "</head><body>",
         f"<h1>{esc(cfg.get('title') or R['results'])}</h1>",
         f"<p><b>{esc(name or R['no_name'])}</b> — {esc(R['id'])} {esc(res['student_id'])}</p>",
         "<div class='scroll'><table><tr><th class='l'>" + esc(R["part"]) + "</th>"
         + "".join(f"<th>{esc(p['part'])}</th>" for p in parts) + f"<th>{esc(R['total'])}</th></tr>"
         f"<tr><td class='l'>{esc(R['points'])}</td>"
         + "".join(f"<td>{p['earned']:g} / {p['points']:g}</td>" for p in parts)
         + f"<td class='total'>{total:g} / {maxtot:g}{' *' if provisional else ''}</td></tr></table></div>"]
    if provisional:
        h.append(f"<p class='muted'>{esc(R['provisional'])}</p>")
    shown_ex = set()
    for p in parts:
        part = p["part"]
        ex = part.rstrip("abcdefghijklmnopqrstuvwxyz") or part
        if ex not in shown_ex:
            shown_ex.add(ex)
            if statements.get(ex):
                h.append(f"<div class='stmt'>{markdown(statements[ex])}</div>")
        h.append(f"<section class='part'><h3>{esc(R['part'])} {esc(part)} <span class='muted'>{p['earned']:g} / "
                 f"{p['points']:g}</span></h3>")
        if statements.get(part):
            h.append(f"<div class='stmt'>{markdown(statements[part])}</div>")
        h.append("<div class='scroll'><table class='subs'><colgroup><col class='c-label'><col class='c-status'>"
                 "<col class='c-pts'><col class='c-ans'><col class='c-key'></colgroup>"
                 f"<tr><th>{esc(R['subpart'])}</th><th>{esc(R['status'])}</th>"
                 f"<th>{esc(R['points'])}</th><th>{esc(R['your_answer'])}</th><th>{esc(R['solution'])}</th></tr>"
                 + "".join(_sub_row(s, cat) for s in p["subs"]) + "</table></div>")
        if p["comment"]:
            h.append(f"<p class='comment'><b>{esc(R['comment'])}:</b> {esc(p['comment'])}</p>")
        code = section_code(sections.get(part, []), classify)
        h.append(f"<details><summary>{esc(R['your_code'])}</summary>"
                 f"{code or '<i class=muted>' + esc(R['no_code']) + '</i>'}</details></section>")
    h.append("</body></html>")
    return "\n".join(h)
