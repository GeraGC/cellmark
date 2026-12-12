import nbformat

from cellmark.config import load_config
from cellmark.notebook import Sections
from cellmark.pipeline.justify import Justify

from .conftest import write_config


def nb(cells):
    out = nbformat.v4.new_notebook()
    for kind, src in cells:
        out.cells.append(nbformat.v4.new_markdown_cell(src) if kind == "md" else nbformat.v4.new_code_cell(src))
    return out


TEMPLATE = [("md", "## Exercise 1"), ("code", "v = vector([1, 2])"), ("md", "**Part (a):** x"), ("code", "# Code"),
            ("code", "e1a_ans = None\nshow(e1a_ans)"), ("md", "**Part (b):** y"), ("code", "e1b_ans = None")]


def test_no_code_detection(tmp_path):
    cfg = load_config(write_config(tmp_path))
    j = Justify(cfg, Sections(cfg), nb(TEMPLATE))
    typed = nb(TEMPLATE[:3] + [("code", "# by hand\nDelta = 7"), ("code", "e1a_ans = [True, False]\nshow(e1a_ans)"),
                               ("md", "**Part (b):** y"), ("code", "e1b_ans = [v in V for v in vs]")])
    assert j.unjustified_parts(typed) == ["1a"]
    computed = nb(TEMPLATE[:3] + [("code", "r = [v in V for v in vs]"), ("code", "e1a_ans = [True, False]")])
    assert j.unjustified_parts(computed) == []
    numpy_typed = nb(TEMPLATE[:3] + [("code", "e1a_ans = np.array([1, 2])")])
    assert j.unjustified_parts(numpy_typed) == ["1a"]


def test_sections_and_tags(tmp_path):
    cfg = load_config(write_config(tmp_path))
    n = nb(TEMPLATE)
    tagged = nbformat.v4.new_code_cell("z = 1")
    tagged.metadata["tags"] = ["section:2c"]
    n.cells.append(tagged)
    secs = Sections(cfg).by_section(n)
    assert list(secs) == ["1", "1a", "1b", "2c"]
    st = Sections(cfg).statements(n)
    assert st["1a"] == "**Part (a):** x"
