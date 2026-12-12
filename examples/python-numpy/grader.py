"""Grader for the sample NumPy exam.

cellmark injects this file, after its check libraries, into the last cell of every submission. It runs in the
student's kernel as plain Python. Names such as check, check_int or check_solution come from the libraries
("python" and "numpy" in config.json); the import below only serves editors and `python grader.py`.
"""
if "__cellmark_injected__" not in globals():
    from cellmark.graderlib.api_numpy import *  # noqa: F403

import numpy as np


def params(student_id):
    """Personalised data: Δ is the last digit of the student ID."""
    return {"delta": int(str(student_id)[-1])}


def keys(p):
    """Reference data for one student, computed from the params (never pasted by hand)."""
    d = p["delta"]
    A = np.array([[1, 2, 0, 1, -1], [2, 4, 1, 3, d], [1, 2, 1, 2, d + 1], [0, 1, 1, 0, 2]], dtype=float)
    bs = [np.array(b, dtype=float) for b in ([1, 2, 1, 0], [0, d, 1, 1], [2, 1, -1, 3])]
    rank = int(np.linalg.matrix_rank(A))
    k = {"A": A, "b": bs, "rank": rank,
         "consistent": [bool(np.linalg.matrix_rank(np.column_stack([A, b])) == rank) for b in bs]}
    k["x1"] = np.linalg.lstsq(A, bs[0], rcond=None)[0]
    k["xp"] = np.linalg.lstsq(A, bs[2], rcond=None)[0]
    k["kernel"] = np.linalg.svd(A)[2][rank:]
    mats = [np.array(m, dtype=float) for m in ([[2, 1], [1, 2]], [[0, -1], [1, 0]], [[3, 1, 0], [0, 3, 0], [0, 0, 1]])]
    k["diag"] = [diagonalizable(m) for m in mats]
    k["M"] = np.array([[4, 1, 1], [1, 4, 1], [1, 1, 4]], dtype=float)
    k["eig"] = np.sort(np.linalg.eigvals(k["M"]).real)
    k["P"] = np.linalg.eigh(k["M"])[1]
    return k


def diagonalizable(X):
    w, V = np.linalg.eig(X)
    return bool(np.all(abs(w.imag) < 1e-9) and np.linalg.matrix_rank(V, tol=1e-8) == X.shape[0])


def general_solution_key(k):
    xp = to_latex(np.round(k["xp"], 4))
    ks = ", ".join(to_latex(np.round(v, 4)) for v in k["kernel"])
    return Latex(r"x = %s + \langle %s \rangle" % (xp, ks))


def chk_D(value, k, ctx, out):
    """D must be P⁻¹MP for the student's own P (2c). If their P is not valid, a diagonal matrix with the
    eigenvalues is consistent with some valid P: carry-forward credit, flagged for the reviewer."""
    D = as_array(value)
    if D.shape != (3, 3):
        out.note(msg("matrix_shape", r=3, c=3))
        return 0
    P = ctx.get("P")
    if P is not None:
        Pm = np.array(P).T
        own = np.linalg.inv(Pm) @ k["M"] @ Pm
        out.key = np.round(own, 6)
        if allclose(D, own):
            return 1
        out.note("It is not P⁻¹MP for your matrix P of part (c).")
        return 0
    is_diag = np.allclose(D, np.diag(np.diag(D)), atol=1e-8)
    if is_diag and allclose(np.sort(np.diag(D)), k["eig"]):
        out.own = 1
        out.flag("CONSISTENCY", "P (2c) is not valid; D is diagonal with the eigenvalues")
        return 0
    out.note("D should be diagonal, with the eigenvalues of M on the diagonal.")
    return 0


def chk_diag(i):
    return lambda v, k, ctx, out: check_bool_at(v, i, k["diag"][i], out, n=3)


CHECKS = [
    check("1a", "rank", "e1a_rank", lambda v, k, ctx, out: check_int(v, k["rank"], out), key=lambda k: k["rank"]),
    check("1b", "consistent", "e1b_consistent",
          lambda v, k, ctx, out: check_bool_list(v, k["consistent"], out, labels=["b1", "b2", "b3"]),
          key=lambda k: k["consistent"], params_dependent=True),
    check("1c", "solution", "e1c_solution", lambda v, k, ctx, out: check_solution(v, k["A"], k["b"][0], out),
          key=lambda k: example(np.round(k["x1"], 4)), params_dependent=True),
    check("1d", "general", "e1d_general_solution", manual=True, key=general_solution_key),
    check("2a", "A1", "e2a_diagonalizable", chk_diag(0), key=lambda k: k["diag"][0]),
    check("2a", "A2", "e2a_diagonalizable", chk_diag(1), key=lambda k: k["diag"][1]),
    check("2a", "A3", "e2a_diagonalizable", chk_diag(2), key=lambda k: k["diag"][2]),
    check("2b", "eigenvalues", "e2b_eigenvalues", lambda v, k, ctx, out: check_values(v, k["eig"], out),
          key=lambda k: k["eig"]),
    check("2c", "P", "e2c_P", lambda v, k, ctx, out: check_eigenvector_matrix(v, k["M"], out, ctx=ctx, save_as="P"),
          key=lambda k: example(np.round(k["P"], 4))),
    check("2d", "D", "e2d_D", chk_D, key=lambda k: np.diag(k["eig"])),
]
