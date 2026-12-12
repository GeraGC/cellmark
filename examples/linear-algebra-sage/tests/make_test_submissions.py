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

# 200013 (Δ = 3): right answers in unusual formats -> full marks, FORMAT_ALT where the format is unusual
nb = copy.deepcopy(SOLS)
header(nb, "200013", "Ada", "Formats")
answers(nb, e1b_rank='"3"', e1c_rref="[list(row) for row in R.rows()]", e1e_consistent='"c, i, i"',
        e2a_dim_V='"3"', e2a_basis_V="V", e2a_basis_W="matrix(QQ, W.basis()).T",
        e2b_sum="V.basis() + W.basis()", e2b_basis_sum="S", e2b_intersection="matrix(QQ, I.basis())",
        e2c_in_V="[str(xi in V) for xi in x]", e2c_in_W="{i: xi in W for i, xi in enumerate(x)}",
        e2d_option="None", e2d_coordinates="matrix(QQ, [[1, 0, 3, 0, 1], [0, 1, 0, -1, -3], [1, 1, 4, 0, -1]])"
        ".solve_left(v)",
        e3a_diagonalizable='{"A1": True, "A2": False, "A3": False, "A4": True}',
        e3b_charpoly="M.charpoly().factor()", e3b_eigenvalues="set(M.eigenvalues())",
        e3b_eigenvectors="{lam: vs for lam, vs, m in M.eigenvectors_right()}",
        e3b_eigenspaces="[(M - lam).right_kernel() for lam in [3, -1, 2]]", e3b_basis_P="matrix(QQ, P)")
# a scaled eigenvector, so that reading the matrix by rows or by columns gives different vectors
cell(nb, "3b-code").source += "\nP = [2 * P[0]] + P[1:]\nPm = matrix(QQ, P).T"
save(nb, "200013.ipynb")

# 200024 (Δ = 4): typical mistakes -> wrong answers with notes; NO_CODE on 1e and 2c (typed, no code);
# 3a A4 wrong (is_diagonalizable() over QQ); FORMAT on 3b.3 (a string); CONVENTION on 3b.7 (P instead of P⁻¹)
nb = copy.deepcopy(SOLS)
header(nb, "200024", "Ben", "Mistakes")
code(nb, "1e-code", "# by hand")
code(nb, "2c-code", "# by hand")
answers(nb, e1b_rank="4", e1c_rref="A", e1d_ginverse="A.T",
        e1e_consistent='["Consistent", "Consistent", "Consistent"]',
        e2a_dim_V="4", e2a_basis_V="[vector(QQ, r) for r in [[1, 0, 2, -1, 0], [0, 1, 1, 0, -2], [1, 1, 0, 0, 1], "
        "[2, -1, 0, -1, 5]]]",
        e2c_in_V="[True, True, False, False]", e2c_in_W="[True, False, False, True]",
        e2c_in_sum="[True, True, True, True]", e2c_in_intersection="[True, False, False, False]",
        e3a_diagonalizable="[Ai.is_diagonalizable() for Ai in (A1, A2, A3, A4)]",
        e3b_charpoly="M.minpoly()", e3b_eigenvectors='"(1,0,1,0) and (0,1,1,0)"', e3b_change_of_basis="Pm")
save(nb, "200024.ipynb")

# 200035 (Δ = 5): carry-forward. A typed with a typo (rank 4): 1b-1e are right for their own A.
# A list of 4 vectors that is not a basis of W, and coordinates of v in it (2d). An invalid basis P, then a
# diagonal matrix with the eigenvalues (3b.6) and the inverse of a valid eigenbasis (3b.7).
nb = copy.deepcopy(SOLS)
header(nb, "200035", "Chen", "CarryForward")
code(nb, "1a-code", "# Code\nA = matrix(QQ, 4, 5, [2, -1, 2, 0, 1,  2, Delta, 4, 1, -Delta,  0, 1, 0, 2, 3,  "
     "1, 0, 2, 2, 4])")
answers(nb, e2a_basis_W="[vector(QQ, [1, 0, 3, 0, 1]), vector(QQ, [0, 1, 0, -1, -3]), vector(QQ, [1, 1, 4, 0, -1]),"
        " vector(QQ, [1, 1, 3, -1, -2])]",
        e2d_option="1", e2d_coordinates="[2, -1, 3, 0]",
        e3b_basis_P="[vector(QQ, [1, 0, 1, 0]), vector(QQ, [0, 1, 1, 0]), vector(QQ, [1, 1, 1, 0]), "
        "vector(QQ, [1, 0, 0, 0])]",
        e3b_matrix_in_P="diagonal_matrix(QQ, [3, -1, 2, 2])",
        e3b_change_of_basis="matrix(QQ, [[1, 0, 1, 0], [0, 1, 1, 0], [1, 1, 1, 0], [0, 0, 0, 1]]).T.inverse()")
save(nb, "200035.ipynb")

# 200046 (Δ = 6) typed another student's ID (Δ = 1) -> ID_MISMATCH, and PARAMS_MISMATCH on the parts that
# depend on Δ: 1a (and 1c-1e, also consistent with their own A), 2c W and V+W
nb = copy.deepcopy(SOLS)
header(nb, "200041", "Dana", "Mismatch")
save(nb, "200046.ipynb")

# 200057: a cell that loops forever and one with a syntax error -> cell errors; the rest is still graded
nb = copy.deepcopy(SOLS)
header(nb, "200057", "Eli", "Crashes")
i = next(k for k, c in enumerate(nb.cells) if c.get("id") == "setup")
loop = nbformat.v4.new_code_cell("while True:\n    pass")
loop["id"] = "loop"
bad = nbformat.v4.new_code_cell("this is not python (((")
bad["id"] = "syntax-error"
nb.cells[i + 1:i + 1] = [loop, bad]
save(nb, "200057.ipynb")

# A file whose name is not a student ID: skipped by `cellmark prepare`
save(copy.deepcopy(TMPL), "no_id.ipynb")
print(sorted(os.listdir(OUT)))
