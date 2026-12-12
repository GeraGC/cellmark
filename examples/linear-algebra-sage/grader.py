"""Grader for the sample Sage exam (examples/linear-algebra-sage).

cellmark injects this file, after the check libraries, into the last cell of every submission. It runs in the
student's kernel as **plain Python**: write ``**`` for powers and ``QQ(1)/2`` for fractions (``1/2`` is 0.5 here).
The Sage names it needs come from ``checks_sage`` (QQ, ZZ, matrix, vector, VectorSpace...) or are imported below;
the student's own names are never used, since students can overwrite ``QQ``, ``x`` or ``vector``.

What it shows:
- properties instead of fixed keys for non-unique answers (bases, generalised inverses, eigenvectors...);
- carry-forward credit: Exercise 1 is re-checked with the student's own A from part (a), 2d with their own
  basis of W, 3b.6-7 with their own basis P;
- parameters per student (Δ = last digit of the ID) and ``params_dependent`` checks;
- a manual part (1f), and an exam-specific flag (CONVENTION, declared in config.json).
"""
if "__cellmark_injected__" not in globals():
    from cellmark.graderlib.api_sage import *  # noqa: F403

from sage.all import AA, latex

# ------------------------------------------------------------------ exam data
VG = matrix(QQ, [[1, 0, 2, -1, 0], [0, 1, 1, 0, -2], [1, 1, 0, 0, 1], [2, -1, 0, -1, 5]])
WG = matrix(QQ, [[1, 0, 3, 0, 1], [0, 1, 0, -1, -3], [1, 1, 4, 0, -1]])
V, W = VG.row_space(), WG.row_space()
SPACES = {"V": V, "W": W, "sum": V + W, "int": V.intersection(W)}
V_2D = vector(QQ, [5, 2, 18, 1, 2])
MATS_3A = [matrix(QQ, [[1, 2], [2, 1]]), matrix(QQ, [[1, 1], [0, 1]]),
           matrix(QQ, [[0, 1, 0], [0, 0, 1], [1, 0, 0]]), matrix(QQ, [[2, 1, 0], [1, 2, 1], [0, 1, 2]])]
KEY_3A = [bool(m.is_diagonalizable(AA)) for m in MATS_3A]  # over the reals (AA), not QQ
M = matrix(QQ, [[2, -1, 1, 0], [3, 2, -3, 0], [3, -1, 0, 0], [0, 0, 0, 2]])
EIG = eigenspaces(M)
EIGENBASIS = [b for lam in sorted(EIG) for b in EIG[lam].basis()]
WORDS = {"Consistent": ["c", "consistent", "compatible", "solvable", "yes", "true"],
         "Inconsistent": ["i", "inconsistent", "incompatible", "no", "false"]}


def matrix_A(d):
    return matrix(QQ, 4, 5, [1, -1, 2, 0, 1, 2, d, 4, 1, -d, 0, 1, 0, 2, 3, 1, 0, 2, 2, 4])


def rhs(d):
    return [vector(QQ, [1, 0, 2, 3]), vector(QQ, [0, 1, 1, d]), vector(QQ, [2, -1, 0, 1])]


def test_vectors(d):
    return [vector(QQ, [d, 1, 2 * d + 1, -d, -2]), vector(QQ, [1, 1, d, 0, 1]), vector(QQ, [0, 0, 1, 1, d]),
            vector(QQ, [1, 0, 3, 0, 1])]


# ------------------------------------------------------------------ personalisation and keys
def params(student_id):
    return {"delta": int(str(student_id)[-1])}


def ex1_keys(A, d):
    """Everything Exercise 1 asks, for a given A (the right one, or the student's own)."""
    r = A.rank()
    xp = A.solve_right(rhs(d)[0]) if A.augment(rhs(d)[0]).rank() == r else None
    return {"A": A, "d": d, "rank": r, "rref": A.rref(),
            "kinds": ["Consistent" if A.augment(b).rank() == r else "Inconsistent" for b in rhs(d)],
            "xp": xp, "kernel": A.right_kernel().basis()}


def keys(p):
    d = p["delta"]
    K = ex1_keys(matrix_A(d), d)
    K["in"] = {name: [bool(x in T) for x in test_vectors(d)] for name, T in SPACES.items()}
    return K


# ------------------------------------------------------------------ Exercise 1
def chk_A(value, K, ctx, out):
    X = as_matrix(value)
    if X.dimensions() == (4, 5) and X != K["A"]:
        ctx["own_A"] = X  # later parts are also checked against the student's own A
    return check_matrix(X, K["A"], out)


def with_own_A(fn, show_key):
    """Check fn(value, keys, out) with the right A; if it fails, again with the student's A from (a):
    an answer right for their own A gets carry-forward credit (own_score)."""
    def chk(value, K, ctx, out):
        s = fn(value, K, out)
        A = ctx.get("own_A")
        if s < 1 and A is not None:
            try:
                K2 = ex1_keys(A, K["d"])
                s2 = fn(value, K2, Out())  # a scratch Out: its notes are about the other A
            except Exception:
                s2 = 0
            if s2 > s:
                out.own = s2
                out.own_key = show_key(K2)
                out.note("Consistent with your matrix A of part (a).")
        return s
    return chk


def general_solution(K):
    if K["xp"] is None:
        return None
    gens = ", ".join(latex(k) for k in K["kernel"])
    return Latex(r"x = %s + \langle %s \rangle" % (latex(K["xp"]), gens))


# ------------------------------------------------------------------ Exercise 2
def chk_in(name):
    labels = ["x1", "x2", "x3", "x4"]
    return lambda v, K, ctx, out: check_bool_list(v, K["in"][name], out, labels=labels)


def chk_2d(value, K, ctx, out):
    """Option 1: coordinates in the student's own basis of W from (a); option 2: in the basis D."""
    raw = ctx["ns"].get("e2d_option", None)
    try:
        option = int(str(raw).strip().strip("'\""))
    except Exception:
        option = None
    c = as_vector(value)
    out.shown = c
    in_D = len(c) == 3 and c * WG == V_2D
    try:
        B = as_vectors(ctx["ns"].get("e2a_basis_W", None))
        B_is_basis = basis_problem(B, W) is None
    except Exception:
        B, B_is_basis = None, False
    in_B = B is not None and len(c) == len(B) and all(len(b) == 5 for b in B) and \
        sum((ci * b for ci, b in zip(c, B)), vector(QQ, [0] * 5)) == V_2D
    out.key = matrix(QQ, B).solve_left(V_2D) if (option == 1 and B_is_basis) else WG.solve_left(V_2D)
    if option not in (1, 2):
        if in_D or (in_B and B_is_basis):
            out.flag("FORMAT_ALT", "no option given; the coordinates are right for " + ("D" if in_D else "(a)"))
            return 1
        out.note("Wrong coordinates (and no option chosen).")
        return 0
    if option == 2:
        if in_D:
            return 1
        if in_B and B_is_basis:
            out.flag("FORMAT_ALT", "option 2, but these are the coordinates in the basis of (a)")
            return 1
        out.note("These are not the coordinates of v in the basis D.")
        return 0
    if in_B and B_is_basis:
        return 1
    if in_B:
        out.own = 1
        out.flag("CONSISTENCY", "coordinates in the basis of (a), which is not a basis of W")
        out.note("Consistent with your answer to (a), but that is not a basis of W.")
        return 0
    if in_D:
        out.flag("FORMAT_ALT", "option 1, but these are the coordinates in D")
        return 1
    out.note("These are not the coordinates of v in your basis of part (a).")
    return 0


# ------------------------------------------------------------------ Exercise 3
def chk_3a(i):
    def chk(value, K, ctx, out):
        s = check_bool_at(value, i, KEY_3A[i], out, n=4)
        if s == 0 and i == 3 and out.shown is False:
            out.note("A4 is symmetric, so it diagonalises over the reals. Careful: is_diagonalizable() works over "
                     "the rationals by default, and the eigenvalues 2 ± √2 are not rational.")
        return s
    return chk


def chk_matrix_in_P(value, K, ctx, out):
    """Must be P⁻¹MP for the student's own P (3b.5). If their P is not valid, a diagonal matrix with the
    eigenvalues is consistent with some valid P: carry-forward, flagged."""
    X = as_matrix(value)
    if X.dimensions() != (4, 4):
        out.note(msg("matrix_shape", r=4, c=4))
        return 0
    P = ctx.get("P")
    if P is not None:
        Pm = matrix(QQ, P).T
        out.key = Pm.inverse() * M * Pm
        if X == out.key:
            return 1
        out.note("It is not the matrix of f in your basis P.")
        return 0
    if X.is_diagonal() and sorted(X.diagonal()) == sorted(M.eigenvalues()):
        out.own = 1
        out.flag("CONSISTENCY", "the basis P (3b.5) is not valid; the matrix is diagonal with the eigenvalues")
        return 0
    out.note("It should be diagonal, with the eigenvalues on the diagonal.")
    return 0


def chk_change_of_basis(value, K, ctx, out):
    """C changes canonical coordinates into P coordinates: C⁻¹ has the vectors of P as columns.
    Giving P itself (P-coordinates into canonical ones) is the classic mistake: CONVENTION."""
    C = as_matrix(value)
    if C.dimensions() != (4, 4) or not C.is_invertible():
        out.note("It should be an invertible 4x4 matrix.")
        return 0
    P = ctx.get("P")
    if P is not None:
        Pm = matrix(QQ, P).T
        out.key = Pm.inverse()
        if C.inverse() == Pm:
            return 1
        if C == Pm:
            out.flag("CONVENTION", "gave P (from P to the canonical basis) instead of P⁻¹")
            out.note("This matrix changes from the basis P to the canonical one; the one asked is its inverse.")
            return 0
        if is_eigenbasis(C.inverse().columns(), M, EIG):
            out.flag("CONSISTENCY", "C⁻¹ has a basis of eigenvectors as columns, but not the P of 3b.5")
            out.note("It does not match your basis P of point 5.")
            return 0
        out.note("The inverse of this matrix should have the vectors of P as columns.")
        return 0
    if is_eigenbasis(C.inverse().columns(), M, EIG):
        out.own = 1
        out.flag("CONSISTENCY", "the basis P (3b.5) is not valid; C⁻¹ has a basis of eigenvectors as columns")
        return 0
    if is_eigenbasis(C.columns(), M, EIG):
        out.flag("CONVENTION", "looks like P (from P to the canonical basis) instead of P⁻¹")
    out.note("The inverse of this matrix should have a basis of eigenvectors as columns.")
    return 0


# ------------------------------------------------------------------ the checks, in the order of the exam
def gens(T):
    return Latex(r"\langle %s \rangle" % gens_latex(T))


CHECKS = [
    # Exercise 1 (every part also checked against the student's own A)
    check("1a", "A", "e1a_A", chk_A, key=lambda K: K["A"], params_dependent=True),
    check("1b", "rank", "e1b_rank",
          with_own_A(lambda v, K, o: check_int(v, K["rank"], o), lambda K: K["rank"]), key=lambda K: K["rank"]),
    check("1c", "rref", "e1c_rref",
          with_own_A(lambda v, K, o: check_matrix(v, K["rref"], o), lambda K: K["rref"]),
          key=lambda K: K["rref"], params_dependent=True),
    check("1d", "ginv", "e1d_ginverse",
          with_own_A(lambda v, K, o: check_generalized_inverse(v, K["A"], o),
                     lambda K: example(K["A"].pseudoinverse())),
          key=lambda K: example(K["A"].pseudoinverse()), params_dependent=True),
    check("1e", "consistent", "e1e_consistent",
          with_own_A(lambda v, K, o: check_word_list(v, K["kinds"], o, WORDS, labels=["b1", "b2", "b3"]),
                     lambda K: K["kinds"]),
          key=lambda K: K["kinds"], params_dependent=True),
    check("1f", "general", "e1f_general_solution", manual=True, key=general_solution),
    # Exercise 2
    check("2a", "dim_V", "e2a_dim_V", lambda v, K, c, o: check_int(v, V.dimension(), o), key=V.dimension()),
    check("2a", "basis_V", "e2a_basis_V", lambda v, K, c, o: check_basis(v, V, o), key=example(V.basis())),
    check("2a", "dim_W", "e2a_dim_W", lambda v, K, c, o: check_int(v, W.dimension(), o), key=W.dimension()),
    check("2a", "basis_W", "e2a_basis_W", lambda v, K, c, o: check_basis(v, W, o), key=example(W.basis())),
    check("2b", "sum", "e2b_sum", lambda v, K, c, o: check_span(v, SPACES["sum"], o), key=gens(SPACES["sum"])),
    check("2b", "dim_sum", "e2b_dim_sum", lambda v, K, c, o: check_int(v, SPACES["sum"].dimension(), o),
          key=SPACES["sum"].dimension()),
    check("2b", "basis_sum", "e2b_basis_sum", lambda v, K, c, o: check_basis(v, SPACES["sum"], o),
          key=example(SPACES["sum"].basis())),
    check("2b", "int", "e2b_intersection", lambda v, K, c, o: check_span(v, SPACES["int"], o),
          key=gens(SPACES["int"])),
    check("2b", "dim_int", "e2b_dim_intersection", lambda v, K, c, o: check_int(v, SPACES["int"].dimension(), o),
          key=SPACES["int"].dimension()),
    check("2b", "basis_int", "e2b_basis_intersection", lambda v, K, c, o: check_basis(v, SPACES["int"], o),
          key=example(SPACES["int"].basis())),
    check("2c", "V", "e2c_in_V", chk_in("V"), key=lambda K: K["in"]["V"], params_dependent=True),
    check("2c", "W", "e2c_in_W", chk_in("W"), key=lambda K: K["in"]["W"], params_dependent=True),
    check("2c", "sum", "e2c_in_sum", chk_in("sum"), key=lambda K: K["in"]["sum"], params_dependent=True),
    check("2c", "int", "e2c_in_intersection", chk_in("int"), key=lambda K: K["in"]["int"], params_dependent=True),
    check("2d", "coords", "e2d_coordinates", chk_2d),
    # Exercise 3
    check("3a", "A1", "e3a_diagonalizable", chk_3a(0), key=KEY_3A[0]),
    check("3a", "A2", "e3a_diagonalizable", chk_3a(1), key=KEY_3A[1]),
    check("3a", "A3", "e3a_diagonalizable", chk_3a(2), key=KEY_3A[2]),
    check("3a", "A4", "e3a_diagonalizable", chk_3a(3), key=KEY_3A[3]),
    check("3b", "charpoly", "e3b_charpoly", lambda v, K, c, o: check_polynomial(v, M.charpoly(), o),
          key=M.charpoly()),
    check("3b", "eigenvalues", "e3b_eigenvalues", lambda v, K, c, o: check_eigenvalues(v, M, o),
          key=sorted(M.eigenvalues())),
    check("3b", "eigenvectors", "e3b_eigenvectors", lambda v, K, c, o: check_eigenvectors(v, M, o),
          key=example(M.eigenvectors_right())),
    check("3b", "eigenspaces", "e3b_eigenspaces", lambda v, K, c, o: check_eigenspaces(v, M, o),
          key=Latex(", ".join(r"E_{%s} = \langle %s \rangle" % (latex(lam), gens_latex(EIG[lam]))
                              for lam in sorted(EIG)))),
    check("3b", "basis_P", "e3b_basis_P", lambda v, K, c, o: check_eigenbasis(v, M, o, ctx=c, save_as="P"),
          key=example(EIGENBASIS)),
    check("3b", "matrix_P", "e3b_matrix_in_P", chk_matrix_in_P,
          key=example(matrix(QQ, EIGENBASIS).T.inverse() * M * matrix(QQ, EIGENBASIS).T)),
    check("3b", "change", "e3b_change_of_basis", chk_change_of_basis,
          key=example(matrix(QQ, EIGENBASIS).T.inverse())),
]
