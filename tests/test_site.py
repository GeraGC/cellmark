"""The site: rendering is escaped, reports never show flags, every page and data file is written."""
import json
import os
import re
import zipfile

import nbformat
import pytest

from cellmark.cli import main
from cellmark.site import render


def test_markdown_keeps_math_and_escapes_html():
    out = render.markdown("Let $a_1 * b_2$ and <script>alert(1)</script> **bold** $$x_{i}*y$$")
    assert "$a_1 * b_2$" in out and "$$x_{i}*y$$" in out
    assert "<script>" not in out and "&lt;script&gt;" in out and "<strong>bold</strong>" in out


def test_outputs_never_insert_student_html():
    cell = nbformat.v4.new_code_cell("x")
    cell.outputs = [nbformat.v4.new_output("display_data", data={"text/html": "<img src=x onerror=alert(1)>",
                                                                  "text/plain": "<b>plain</b>"}),
                    nbformat.v4.new_output("stream", name="stdout", text="<i>out</i>")]
    html = render.outputs(cell)
    assert "onerror" not in html and "&lt;b&gt;plain&lt;/b&gt;" in html and "&lt;i&gt;out&lt;/i&gt;" in html


def test_code_line_classes():
    tmpl = nbformat.v4.new_notebook()
    tmpl.cells.append(nbformat.v4.new_code_cell("e1a_x = None\nshow(e1a_x)"))
    classify = render.LineClassifier(tmpl, "e{part}_")
    html = render.code_lines("y = 2\ne1a_x = y\nshow(e1a_x)", classify)
    assert re.findall(r"class='ln ([a-z]*)'", html) == ["", "ans", "tmpl"]
    assert "\n" not in html  # one block per line: no blank lines between them


@pytest.mark.kernel
def test_site_from_numpy_example(numpy_example, monkeypatch):
    monkeypatch.chdir(numpy_example)
    assert main(["all", "--dir", "tests/submissions"]) == 0
    site = numpy_example / "site"
    for f in ("index.html", "student.html", "stats.html", "assets/app.js", "assets/cellmark.css",
              "assets/mathjax/tex-svg.js", "assets/mathjax/input/tex/extensions/color.js", "data/exam.js",
              "data/students.js", "data/s/100024.js", "notebooks/100024.ipynb", "notebooks/100024.submitted.ipynb"):
        assert (site / f).exists(), f
    students = json.loads((site / "data" / "students.js").read_text().split("CELLMARK.students = ", 1)[1].rstrip(";\n"))
    s = {x["id"]: x for x in students}
    assert s["100024"]["total"] == 2.0
    codes = {f["code"] for p in s["100024"]["parts"] for b in p["subs"] for f in b["flags"]}
    assert "NO_CODE" in codes  # teachers see the flags...
    for fn in os.listdir(site / "reports"):  # ...students never do
        text = (site / "reports" / fn).read_text()
        for code in ("NO_CODE", "FORMAT_ALT", "PARAMS_MISMATCH", "CONSISTENCY", "ID_MISMATCH"):
            assert code not in text, (fn, code)
    assert "src=\"assets/mathjax/tex-svg.js\"" in (site / "student.html").read_text()  # bundled: works offline
    report = (site / "reports" / os.listdir(site / "reports")[0]).read_text()
    assert "src=\"../assets/mathjax/tex-svg.js\"" in report and "cdn.jsdelivr.net" in report  # CDN when alone
    with zipfile.ZipFile(numpy_example / "output" / "feedback.zip") as z:
        assert sorted(z.namelist()) == sorted(os.listdir(site / "reports"))
    review_copy = nbformat.read(site / "notebooks" / "100057.ipynb", as_version=4)
    assert not any("cellmark-grader" in c.metadata.get("tags", []) for c in review_copy.cells)
    assert any(c.source.startswith("# [cellmark] DISABLED") for c in review_copy.cells)  # the infinite loop
    # Sagebrush links: off by default; switched on, every part gets one, built from the review copy
    def detail(sid):
        return json.loads((site / "data" / "s" / f"{sid}.js").read_text().split("] = ", 1)[1].rstrip(";\n"))
    assert "sagebrush" not in detail("100057")
    assert '"sagebrush": false' in (site / "data" / "exam.js").read_text()
    cfg = json.loads((numpy_example / "config.json").read_text())
    cfg.setdefault("site", {})["sagebrush"] = True
    (numpy_example / "config.json").write_text(json.dumps(cfg))
    assert main(["report"]) == 0
    from cellmark.site import sagebrush
    sb = detail("100057")["sagebrush"]
    assert sorted(sb["parts"]) == sorted(p["part"] for p in s["100057"]["parts"])
    cells = sagebrush.decode(sb["all"].split("z=", 1)[1])
    code = "\n".join(c for c in cells if isinstance(c, str))
    assert "__cellmark" not in code and "cellmark_main" not in code  # no grader cell
    assert "# [cellmark] DISABLED" in code  # the infinite loop does not hang the reviewer's tab
