"""Builds tests/submissions/<id>.ipynb: fictional students, each exercising some of the grader's checks.

    python tests/make_test_submissions.py
    cellmark test

What each one should get is in tests/expected.json. The solutions and the blank template are tested too
(config "test"), so they are not here.
"""
import copy
import os
import re

import nbformat

HERE = os.path.dirname(os.path.abspath(__file__))
EXAM = os.path.dirname(HERE)
OUT = os.path.join(HERE, "submissions")
SOLS = nbformat.read(os.path.join(EXAM, "exam_solutions.ipynb"), as_version=4)
TMPL = nbformat.read(os.path.join(EXAM, "exam.ipynb"), as_version=4)


def cell(nb, cid):
    return next(c for c in nb.cells if c.get("id") == cid)


def code(nb, cid, src):
    """Replace the source of a cell, by id."""
    cell(nb, cid).source = src


def answers(nb, **kw):
    """Set answer lines `var = ...` (each must appear in exactly one cell)."""
    for var, rhs in kw.items():
        rx = re.compile(r"^%s\s*=.*$" % re.escape(var), re.M)
        hits = [c for c in nb.cells if c.cell_type == "code" and rx.search(c.source)]
        assert len(hits) == 1, (var, len(hits))
        hits[0].source = rx.sub(lambda m, var=var, rhs=rhs: f"{var} = {rhs}", hits[0].source, count=1)


def header(nb, sid, name, surname="Test"):
    code(nb, "header", f'NAME = "{name}"\nSURNAME = "{surname}"\nSTUDENT_ID = "{sid}"')


def save(nb, name):
    nbformat.write(nb, os.path.join(OUT, name))


os.makedirs(OUT, exist_ok=True)
for fn in os.listdir(OUT):
    if fn.endswith(".ipynb"):
        os.remove(os.path.join(OUT, fn))

# 100013 (Δ = 3): right answers in unusual formats -> full marks, FORMAT_ALT where the format is unusual
nb = copy.deepcopy(SOLS)
header(nb, "100013", "Ada", "Formats")
answers(nb, e1a_rank='"3"', e1b_consistent='"true false yes"', e1c_solution="x1.reshape(-1, 1)",
        e2a_diagonalizable='{"A1": True, "A2": False, "A3": False}', e2b_eigenvalues="{6.0, 3.0}",
        e2c_P="P.T")
save(nb, "100013.ipynb")

# 100024 (Δ = 4): typical mistakes -> wrong answers with notes; NO_CODE on 1b (typed booleans, no code)
nb = copy.deepcopy(SOLS)
header(nb, "100024", "Ben", "Mistakes")
code(nb, "1b-code", "# done by hand")
answers(nb, e1a_rank="4", e1b_consistent="[True, True, True]", e1c_solution="[1, 1, 1, 1, 1]",
        e2a_diagonalizable="[True, True, False]", e2b_eigenvalues="[6, 3, 1]", e2c_P="M", e2d_D="M")
save(nb, "100024.ipynb")

# 100035 (Δ = 5): P is not valid, but D is diagonal with the eigenvalues -> carry-forward + CONSISTENCY
nb = copy.deepcopy(SOLS)
header(nb, "100035", "Chen", "CarryForward")
answers(nb, e2c_P="np.array([[1, 1, 0], [1, 0, 1], [1, 0, 0]])", e2d_D="np.diag([6.0, 3.0, 3.0])")
save(nb, "100035.ipynb")

# 100046 (Δ = 6) typed another student's ID (Δ = 1) -> ID_MISMATCH; 1b only right with Δ = 1: PARAMS_MISMATCH
nb = copy.deepcopy(SOLS)
header(nb, "100041", "Dana", "Mismatch")
save(nb, "100046.ipynb")

# 100057: a cell that loops forever and one with a syntax error -> cell errors; the rest is still graded
nb = copy.deepcopy(SOLS)
header(nb, "100057", "Eli", "Crashes")
i = next(k for k, c in enumerate(nb.cells) if c.get("id") == "ex1-data")
loop = nbformat.v4.new_code_cell("while True:\n    pass")
loop["id"] = "loop"
bad = nbformat.v4.new_code_cell("this is not python (((")
bad["id"] = "syntax-error"
nb.cells[i + 1:i + 1] = [loop, bad]
save(nb, "100057.ipynb")

# A file whose name is not a student ID: skipped by `cellmark prepare`
save(copy.deepcopy(TMPL), "no_id.ipynb")
print(sorted(os.listdir(OUT)))
