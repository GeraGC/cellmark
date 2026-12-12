"""HTML for markdown, code and outputs. Everything coming from notebooks is escaped: student HTML outputs are
never inserted as HTML (text/latex, images and text are used instead)."""
import base64
import html
import re

import mistune
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer

from ..notebook import is_grader_cell

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_MATH = re.compile(r"(\$\$.+?\$\$|\\\[.+?\\\]|\\\(.+?\\\)|(?<![\\$])\$(?!\s)[^$\n]+?(?<![\\\s])\$)", re.S)
_md = mistune.create_markdown(escape=True, plugins=["table", "strikethrough"])
_FORMATTER = HtmlFormatter(nowrap=True)
_LEXER = PythonLexer()


def esc(s):
    return html.escape(str(s), quote=True)


def markdown(src):
    """Markdown to HTML with the math left untouched for MathJax (and raw HTML escaped)."""
    maths = []

    def keep(m):
        maths.append(m.group(0))
        return f"\x00MATH{len(maths) - 1}\x00"
    protected = _MATH.sub(keep, src or "")
    out = _md(protected)
    return re.sub(r"\x00MATH(\d+)\x00", lambda m: html.escape(maths[int(m.group(1))], quote=False), out)


def code_lines(src, classify=None):
    """Highlighted code, one <span class="ln ..."> per line. classify(line) -> extra class ("tmpl", "ans", "")."""
    hl = highlight(src, _LEXER, _FORMATTER).rstrip("\n").split("\n") if src.strip() else []
    lines = src.split("\n")
    out = []
    for i, h in enumerate(hl):
        cls = classify(lines[i]) if classify and i < len(lines) else ""
        out.append(f"<span class='ln {cls}'>{h or ' '}</span>")
    return "".join(out)


class LineClassifier:
    """Marks lines identical to the template ("tmpl", dimmed) and answer assignments ("ans", emphasised)."""

    def __init__(self, template_nb, answer_prefix):
        self.template = {line.strip() for c in template_nb.cells if c.cell_type == "code"
                         for line in c.source.split("\n") if line.strip()}
        base = (re.escape(answer_prefix).replace(re.escape("{part}"), r"\d+[a-z]")
                .replace(re.escape("{ex}"), r"\d+").replace(re.escape("{letter}"), "[a-z]"))
        self.rx_ans = re.compile(r"^\s*" + base + r"\w*\s*=(?!=)")

    def __call__(self, line):
        if self.rx_ans.match(line) and line.strip() not in self.template:
            return "ans"
        if not line.strip() or line.strip() in self.template:
            return "tmpl"
        return ""


def _text(o):
    t = o.get("text", "")
    return "".join(t) if isinstance(t, list) else t


def _data(d, k):
    v = d.get(k, "")
    return "".join(v) if isinstance(v, list) else v


def outputs(cell):
    parts = []
    for o in cell.get("outputs", []):
        t = o.get("output_type")
        if t == "stream":
            cls = "err" if o.get("name") == "stderr" else ""
            parts.append(f"<pre class='out {cls}'>{esc(ANSI.sub('', _text(o)))}</pre>")
        elif t in ("execute_result", "display_data"):
            d = o.get("data", {})
            if "image/png" in d:
                parts.append(f"<img class='out' alt='' src='data:image/png;base64,{_data(d, 'image/png').strip()}'>")
            elif "image/jpeg" in d:
                parts.append(f"<img class='out' alt='' src='data:image/jpeg;base64,{_data(d, 'image/jpeg').strip()}'>")
            elif "image/svg+xml" in d:  # as an <img>: scripts in the SVG never run
                svg = base64.b64encode(_data(d, "image/svg+xml").encode()).decode()
                parts.append(f"<img class='out' alt='' src='data:image/svg+xml;base64,{svg}'>")
            elif "text/latex" in d:
                parts.append(f"<div class='out math'>{esc(_data(d, 'text/latex'))}</div>")
            elif "text/markdown" in d:
                parts.append(f"<div class='out md'>{markdown(_data(d, 'text/markdown'))}</div>")
            elif "text/plain" in d:
                parts.append(f"<pre class='out'>{esc(_data(d, 'text/plain'))}</pre>")
        elif t == "error":
            tb = ANSI.sub("", "\n".join(o.get("traceback", [])[-4:]))
            if o.get("ename") in ("KeyboardInterrupt", "CellTimeoutError"):
                tb = "Interrupted: the cell ran longer than the time limit.\n" + tb
            parts.append(f"<pre class='out err'>{esc(tb or (o.get('ename', '') + ': ' + o.get('evalue', '')))}</pre>")
    return "".join(parts)


def code_cell(cell, classify=None):
    src = cell.source
    if not src.strip() and not cell.get("outputs"):
        return ""
    all_tmpl = classify is not None and all(classify(line) == "tmpl" for line in src.split("\n"))
    count = cell.get("execution_count")
    prompt = f"<span class='prompt'>[{count if count is not None else ' '}]</span>"
    return (f"<div class='cell code{' tmplcell' if all_tmpl else ''}'>{prompt}"
            f"<pre class='src'>{code_lines(src, classify)}</pre>{outputs(cell)}</div>")


def section_code(cells, classify):
    """The code cells of one part (what the student wrote and what it printed)."""
    return "".join(code_cell(c, classify) for c in cells if c.cell_type == "code")


def notebook(nb, sections, classify):
    """The whole notebook (minus cellmark's cells), with an anchor where each section starts."""
    out, last = [], None
    for sec, cell in sections.iter(nb):
        if sec != last:
            out.append(f"<a class='anchor' id='nb-{esc(sec)}'></a>")
            last = sec
        if cell.cell_type == "markdown":
            out.append(f"<div class='cell md'>{markdown(cell.source)}</div>")
        elif cell.cell_type == "code":
            out.append(code_cell(cell, classify))
        else:
            out.append(f"<pre class='cell raw'>{esc(cell.source)}</pre>")
    return "".join(out)


def review_copy(nb):
    """A copy for teachers to open in Jupyter: without the grader cell, with timed-out cells disabled."""
    import copy
    nb = copy.deepcopy(nb)
    nb.cells = [c for c in nb.cells if not is_grader_cell(c)]
    for c in nb.cells:
        if c.cell_type == "code" and any(o.get("ename") in ("KeyboardInterrupt", "CellTimeoutError")
                                         for o in c.get("outputs", [])):
            c.source = ("# [cellmark] DISABLED: this cell ran out of time in the automatic run.\n"
                        + "\n".join("# " + line for line in c.source.splitlines()))
    nb.metadata.pop("cellmark", None)
    return nb
