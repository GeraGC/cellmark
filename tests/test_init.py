import json
import os

import nbformat
import pytest

from cellmark.cli import main
from cellmark.config import load_config
from cellmark.init import detect_answers, detect_structure, detect_students, from_notebook, from_template

from .conftest import EXAMPLES


def test_detects_the_examples_structure():
    for ex in ("linear-algebra-sage", "python-numpy"):
        nb = nbformat.read(os.path.join(EXAMPLES, ex, "exam.ipynb"), as_version=4)
        lang, _, _, secs = detect_structure(nb)
        answers, prefix = detect_answers(secs)
        cfg = load_config(os.path.join(EXAMPLES, ex, "config.json"))
        assert lang == "en" and prefix == "e{part}_"
        assert sorted(answers) == sorted(cfg["parts"])  # every part of the exam, nothing else
        assert detect_students(secs) == ("STUDENT_ID", {"first_name": "NAME", "last_name": "SURNAME"})


def _nb(cells):
    nb = nbformat.v4.new_notebook()
    for kind, src in cells:
        nb.cells.append(nbformat.v4.new_markdown_cell(src) if kind == "md" else nbformat.v4.new_code_cell(src))
    return nb


def test_other_languages_and_naming():
    nb = _nb([("code", 'NOM = ""\nCOGNOMS = ""\nNIU = ""'), ("md", "**Exercici 1:** Sigui A..."),
              ("code", "A3 = 1"), ("md", "**Apartat (a):** Rang"), ("code", "exercici_1_a = None"),
              ("md", "**Apartat (b):** Inversa"), ("code", "x = 2\nexercici_1_b = None")])
    lang, _, _, secs = detect_structure(nb)
    answers, prefix = detect_answers(secs)
    assert lang == "ca" and prefix == "exercici_{ex}_{letter}"
    assert answers == {"1a": [("exercici_1_a", "answer")], "1b": [("exercici_1_b", "answer")]}
    assert detect_students(secs) == ("NIU", {"first_name": "NOM", "last_name": "COGNOMS"})


def test_from_notebook_interactive(tmp_path):
    answers = iter(["python3", "My exam", "en", "", "", "plain", "8", "ask", "3", "1", "2", "", "", "", "", "", "0.5"])
    nb = os.path.join(EXAMPLES, "python-numpy", "exam.ipynb")
    sols = os.path.join(EXAMPLES, "python-numpy", "exam_solutions.ipynb")
    cfg = from_notebook(str(tmp_path / "ex"), nb, solutions=sols, inp=lambda q: next(answers), log=lambda *a: None)
    assert cfg["title"] == "My exam" and cfg["marking"]["carry_forward_fraction"] == 0.5
    assert cfg["students"]["id_pattern"] == "^[0-9]{6}$" and cfg["test"]["blank_id"] == "000000"
    pts = {p: c["points"] for p, c in cfg["parts"].items()}
    assert pts["1a"] == 3 and pts["1b"] == 1 and pts["1c"] == 2 and sum(pts.values()) == 11  # 8 parts, default 1
    loaded = load_config(str(tmp_path / "ex" / "config.json"))
    assert loaded.grader_libs == ["numpy"] and (tmp_path / "ex" / "exam.ipynb").exists()
    grader = (tmp_path / "ex" / "grader.py").read_text()
    compile(grader, "grader.py", "exec")
    assert grader.count("manual=True),  # TODO") == 8
    assert "review/" in (tmp_path / "ex" / ".gitignore").read_text()


@pytest.mark.kernel
def test_init_yes_then_test_passes(tmp_path, monkeypatch):
    folder = tmp_path / "new"
    nb = os.path.join(EXAMPLES, "python-numpy", "exam.ipynb")
    sols = os.path.join(EXAMPLES, "python-numpy", "exam_solutions.ipynb")
    assert main(["init", str(folder), "--yes", "--notebook", nb, "--solutions", sols]) == 0
    monkeypatch.chdir(folder)
    assert main(["test"]) == 0  # every check is a manual stub: solutions and blank pass trivially
    assert main(["report"]) == 0 and (folder / "site" / "config.html").exists()


def test_template_and_refusals(tmp_path):
    from_template(str(tmp_path / "t"), "sage", log=lambda *a: None)
    cfg = json.loads((tmp_path / "t" / "config.json").read_text())
    assert cfg["exam_id"] == "t" and (tmp_path / "t" / "grader.py").exists()
    assert "input/" in (tmp_path / "t" / ".gitignore").read_text()
    with pytest.raises(SystemExit):
        from_template(str(tmp_path / "t"), "python", log=lambda *a: None)  # not empty


def test_template_copy_skips_compiled_files(tmp_path, monkeypatch):
    """pip compiles the template's grader.py on install: the copy must not carry __pycache__ along."""
    import shutil
    from importlib import resources

    import cellmark.init as init_mod
    pkg = tmp_path / "pkg"
    shutil.copytree(str(resources.files("cellmark").joinpath("templates")), pkg / "templates")
    (pkg / "templates" / "python" / "__pycache__").mkdir(exist_ok=True)
    (pkg / "templates" / "python" / "__pycache__" / "grader.cpython-312.pyc").write_bytes(b"x")
    monkeypatch.setattr(init_mod.resources, "files", lambda _pkg: pkg)
    from_template(str(tmp_path / "t"), "python", log=lambda *a: None)
    assert (tmp_path / "t" / "grader.py").exists()
    assert not (tmp_path / "t" / "__pycache__").exists()
