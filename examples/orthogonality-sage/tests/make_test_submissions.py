"""Builds tests/submissions/<id>.ipynb: fictional students, each exercising some of the grader's checks.

    python tests/make_test_submissions.py
    cellmark test

What each one should get is in tests/expected.json. The solutions and the blank template are tested too
(config "test"), so they are not here. Delta is the last digit of the student's typed ID.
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

# 300013 (Delta = 3): right answers in other formats; all full marks, no flags
nb = copy.deepcopy(SOLS)
header(nb, "300013", "Ada", "Formats")
answers(nb,
        e1a_det='"13"',                                   # a numeric string
        e1b_values="[-2, 1, 1]",                          # a repeated value
        e2a_orthogonal_basis="[vector(QQ, [-1, 2, 2, -1]), vector(QQ, [1, 1, 0, 1]), vector(QQ, [1, -2, 3, 1])]",
        e2b_projection="list(p)",                         # a list instead of a vector
        e3a_normal_matrix="[list(row) for row in N.rows()]",
        e3a_normal_rhs="list(r)",
        e3b_coefficients="list(ab)")
save(nb, "300013.ipynb")

# 300024 (Delta = 4): typical mistakes. 1a, 1b, 2a, 2b, 2c, 3a.matrix and 3b wrong; 3b is a string (FORMAT)
nb = copy.deepcopy(SOLS)
header(nb, "300024", "Ben", "Mistakes")
answers(nb,
        e1a_det="9",                                      # arithmetic slip (the right one is 11)
        e1b_values="[1]",                                 # forgets t = -2
        e2a_orthogonal_basis="[vector(QQ, [1, 1, 0, 1]), vector(QQ, [1, 0, 1, 1]), vector(QQ, [0, 1, 1, 0])]",
        e2b_projection="v",                               # v itself, not its projection
        e2c_distance="float(dist)",                       # a decimal, not the exact value
        e3a_normal_matrix="matrix(QQ, [[4, 6], [6, 15]])",  # one entry wrong
        e3a_normal_rhs="r",
        e3b_coefficients='"(1, 2)"')                      # a string
save(nb, "300024.ipynb")

# 300035 (Delta = 5): carry-forward.
# 2b: projection computed with the non-orthogonal rows of U (wrong), then 2c is the distance from that p:
#     right for the student's own p, so `own` with CONSISTENCY.
# 3a: normal matrix with a typo (15 instead of 14), 3b solved with that matrix: `own`.
nb = copy.deepcopy(SOLS)
header(nb, "300035", "Chen", "CarryForward")
code(nb, "2b-code", "# Code\np = sum((v * g) / (g * g) * g for g in OB)\n"
     "p_own = sum((v * g) / (g * g) * g for g in U.rows())   # the rows of U, not an orthogonal basis")
answers(nb,
        e2b_projection="p_own",
        e2c_distance="(v - p_own).norm()",
        e3a_normal_matrix="matrix(QQ, [[4, 6], [6, 15]])",
        e3b_coefficients="list(matrix(QQ, [[4, 6], [6, 15]]).solve_right(r))")
save(nb, "300035.ipynb")

# 300046: typed someone else's ID (300041, Delta = 1) in the notebook; the file is 300046 (Delta = 6).
# The answers are computed from the typed ID, so they are right for Delta = 1 only: ID_MISMATCH, and
# PARAMS_MISMATCH on the parts that depend on Delta (1a, 2b, 2c, 3a.rhs, 3b).
nb = copy.deepcopy(SOLS)
header(nb, "300041", "Dana", "Mismatch")
save(nb, "300046.ipynb")

# 300057: garbage and crashes. A string (1b), a list of strings (2b), a string (3a.matrix), an answer
# never assigned (2a), and a cell that raises before 3b's answer (undefined). A cell that loops forever
# and one with a syntax error before exercise 1.
nb = copy.deepcopy(SOLS)
header(nb, "300057", "Eli", "Crashes")
i = next(k for k, c in enumerate(nb.cells) if c.get("id") == "setup")
loop = nbformat.v4.new_code_cell("while True:\n    pass")
loop["id"] = "loop"
bad = nbformat.v4.new_code_cell("this is not python (((")
bad["id"] = "syntax-error"
nb.cells[i + 1:i + 1] = [loop, bad]
code(nb, "2a-answer", "# I did not get to this one")
code(nb, "3b-code", "# Code\nab = 1/0")
answers(nb,
        e1b_values='"none"',
        e2b_projection='["a", "b", "c", "d"]',
        e3a_normal_matrix='"A.T*A"')
save(nb, "300057.ipynb")

print(sorted(os.listdir(OUT)))
