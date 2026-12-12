"""Grader for the exam "Sample exam: orthogonality and least squares" (SageMath).

Runs in the student's kernel as plain Python: powers are ``**``, fractions are ``QQ(1)/2``.
Parts 1a, 1b, 2a-2c, 3a, 3b are automatic; 3c (the explanation) is graded by hand.
Δ is the last digit of the student ID (params), so every check whose key depends on it is
``params_dependent``. Carry-forward: 2c from the student's own projection (2b), 3b from their own normal
equations (3a), except when those are right for the ID typed in the notebook (PARAMS_MISMATCH covers that).
Non-unique answers (orthogonal basis) are checked by their property; the distance must be exact.
"""
if "__cellmark_injected__" not in globals():
    from cellmark.graderlib.api_sage import *  # noqa: F403

from sage.all import PolynomialRing, sqrt  # QQ, matrix, vector... come from checks_sage

# ------------------------------------------------------------------ exam data (same for everyone)
UG = matrix(QQ, [[1, 1, 0, 1], [1, 0, 1, 1], [0, 1, 1, 0]])   # rows span U
U = UG.row_space()
AG = matrix(QQ, [[1, 0], [1, 1], [1, 2], [1, 3]])
OB = [vector(QQ, r) for r in UG.gram_schmidt()[0].rows()]       # one orthogonal basis (example only)
_Rt = PolynomialRing(QQ, "t")
_t = _Rt.gen()
T_VALUES = sorted(r for r, m in matrix(_Rt, [[_t, 1, 1], [1, _t, 1], [1, 1, _t]]).det().roots())


# ------------------------------------------------------------------ personalisation and keys
def params(student_id):
    return {"delta": int(str(student_id)[-1])}


def keys(p):
    d = p["delta"]
    B = matrix(QQ, [[2, 1, 0], [d, 3, 1], [1, 0, d + 1]])
    v = vector(QQ, [d, 1, 2, -1])
    proj = UG.T * (UG * UG.T).inverse() * UG           # orthogonal projection onto U, as a matrix
    p = proj * v
    dist2 = (v - p) * (v - p)                          # the squared distance is rational
    y = vector(QQ, [1, 3, d, 6])
    N = AG.T * AG
    r = AG.T * y
    return {"delta": d, "det": int(B.det()), "v": v, "p": p, "dist": sqrt(dist2),
            "N": N, "r": r, "x": N.solve_right(r)}


# ------------------------------------------------------------------ carry-forward
def typed_id_keys(ctx):
    """The keys for the ID typed in the notebook, if it differs from the file's (else None)."""
    typed = ctx.get("notebook_id")
    if not typed or ctx.get("rerun"):
        return None
    try:
        p = params(typed)
    except Exception:  # not an ID
        return None
    return None if p == ctx["params"] else keys(p)


def chk_distance(value, K, ctx, out):
    s = check_exact_number(value, K["dist"], out)
    if s == 1:
        return 1
    # carry-forward: the distance computed from the student's own projection of part (b)
    try:
        p_own = as_vector(ctx["ns"].get("e2b_projection", None))
        d_own = (K["v"] - p_own).norm()
        if p_own != K["p"] and check_exact_number(value, d_own, Out()) == 1:
            out.own = 1
            out.own_key = d_own
            out.flag("CONSISTENCY", "the distance is right for the student's own projection (b)")
            out.note("Consistent with your projection of part (b), which is not right.")
    except Exception:
        pass
    return s


def chk_coefficients(value, K, ctx, out):
    s = check_vector(value, K["x"], out)
    if s == 1:
        return 1
    # carry-forward: the solution of the student's own normal equations from part (a)
    try:
        N_own = as_matrix(ctx["ns"].get("e3a_normal_matrix", None))
        r_own = as_vector(ctx["ns"].get("e3a_normal_rhs", None))
    except Exception:
        return s
    if N_own == K["N"] and r_own == K["r"]:  # the student's equations are right: nothing to carry forward
        return s
    T = typed_id_keys(ctx)
    if T is not None and N_own == T["N"] and r_own == T["r"]:  # right for the typed ID: PARAMS_MISMATCH's job
        return s
    try:
        x_own = N_own.solve_right(r_own)
    except Exception:  # their N is singular, or the sizes don't match
        return s
    if x_own != K["x"] and check_vector(value, x_own, Out()) == 1:
        out.own = 1
        out.own_key = x_own
        out.flag("CONSISTENCY", "right for the student's own normal equations of part (a)")
        out.note("Consistent with your normal equations of part (a), which are not right.")
    return s


# ------------------------------------------------------------------ the checks, in the order of the exam
CHECKS = [
    check("1a", "det", "e1a_det",
          lambda v, k, ctx, out: check_int(v, k["det"], out),
          key=lambda k: k["det"], params_dependent=True),
    check("1b", "values", "e1b_values",
          lambda v, k, ctx, out: check_number_set(v, T_VALUES, out),
          key=lambda k: T_VALUES),
    check("2a", "orthogonal_basis", "e2a_orthogonal_basis",
          lambda v, k, ctx, out: check_orthogonal_basis(v, U, out),
          key=example(OB)),
    check("2b", "projection", "e2b_projection",
          lambda v, k, ctx, out: check_vector(v, k["p"], out),
          key=lambda k: k["p"], params_dependent=True),
    check("2c", "distance", "e2c_distance", chk_distance,
          key=lambda k: k["dist"], params_dependent=True),
    check("3a", "normal_matrix", "e3a_normal_matrix",
          lambda v, k, ctx, out: check_matrix(v, k["N"], out),
          key=lambda k: k["N"]),
    check("3a", "normal_rhs", "e3a_normal_rhs",
          lambda v, k, ctx, out: check_vector(v, k["r"], out),
          key=lambda k: k["r"], params_dependent=True),
    check("3b", "coefficients", "e3b_coefficients", chk_coefficients,
          key=lambda k: k["x"], params_dependent=True),
    check("3c", "explanation", "e3c_explanation", manual=True,
          key="The normal equations A^T(y - A x) = 0 say that the residual is orthogonal to every column of A."),
]
