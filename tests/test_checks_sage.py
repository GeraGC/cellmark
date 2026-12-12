"""Checks of the Sage library. Skipped unless Sage is importable (run them with Sage's Python)."""
import pytest

pytest.importorskip("sage.all")

from sage.all import QQ, RR, SR, Integer, matrix, sqrt, var, vector  # noqa: E402

from cellmark.graderlib.api_sage import (  # noqa: E402
    Format,
    Out,
    as_vectors,
    check_basis,
    check_eigenbasis,
    check_eigenspaces,
    check_eigenvalues,
    check_eigenvectors,
    check_exact_number,
    check_generalized_inverse,
    check_int,
    check_matrix,
    check_orthogonal_basis,
    check_polynomial,
    check_span,
    check_vector,
    to_latex,
    value_set,
)

pytestmark = pytest.mark.sage

V = matrix(QQ, [[1, 0, 1], [0, 1, 1]]).row_space()
M = matrix(QQ, [[2, 0, 0], [0, 3, 1], [0, 0, 3]])  # not diagonalisable: E2 = <e1>, E3 = <e2>
N = matrix(QQ, [[2, 1], [1, 2]])                    # eigenvalues 1, 3


def codes(out):
    return [f["code"] for f in out.flags]


def test_basis_formats():
    assert check_basis([vector([1, 0, 1]), [1, 1, 2]], V, Out()) == 1
    out = Out()
    assert check_basis(V, V, out) == 1 and codes(out) == ["FORMAT_ALT"]
    out = Out()
    assert check_basis(matrix(QQ, [[1, 0], [0, 1], [1, 1]]), V, out) == 1 and codes(out) == ["FORMAT_ALT"]
    out = Out()
    assert check_basis([[1, 0, 1], [2, 0, 2]], V, out) == 0 and "independent" in out.notes[0]
    with pytest.raises(Format):
        check_basis("1,0,1", V, Out())


def test_span_and_int():
    assert check_span([[1, 0, 1], [0, 1, 1], [1, 1, 2]], V, Out()) == 1
    assert check_int(QQ(2), V.dimension(), Out()) == 1


def test_as_vectors_guards_parents():
    with pytest.raises(Format):
        as_vectors(QQ)


def test_matrices():
    A = matrix(QQ, [[1, 2], [2, 4]])
    assert check_matrix([[1, 2], [2, 4]], A, Out()) == 1
    out = Out()
    assert check_matrix(matrix(QQ, [[1, 2, 3]]), matrix(QQ, [[1], [2], [3]]), out) == 0 and "transposed" in out.notes[0]
    G = A.pseudoinverse()
    assert check_generalized_inverse(G, A, Out()) == 1
    assert check_generalized_inverse(matrix(QQ, [[1, 0], [0, 0]]), A, Out()) == 1  # A G A = A
    assert check_generalized_inverse(matrix(QQ, 2, 2, 0), A, Out()) == 0


def test_polynomial_any_form():
    x = var("x")
    key = N.charpoly()
    assert check_polynomial((x - 1) * (x - 3), key, Out()) == 1
    assert check_polynomial("t^2 - 4*t + 3", key, Out()) == 1
    assert check_polynomial(key.factor(), key, Out()) == 1
    out = Out()
    assert check_polynomial(-key, key, out) == 0 and out.notes == ["Wrong sign."]


def test_eigen_checks():
    assert check_eigenvalues([1, 3], N, Out()) == 1
    assert check_eigenvalues(N.charpoly().roots(), N, Out()) == 1
    assert check_eigenvalues({3: 1, 1: 1}, N, Out()) == 1
    assert check_eigenvectors(N.eigenvectors_right(), N, Out()) == 1
    out = Out()
    assert check_eigenvectors([vector([1, 1])], N, out) == QQ(1) / 2 and out.notes
    assert check_eigenspaces(N.eigenspaces_right(), N, Out()) == 1
    assert check_eigenspaces([(M - 2).right_kernel(), (M - 3).right_kernel()], M, Out()) == 1
    ctx = {}
    P = matrix(QQ, [[1, 1], [-1, 1]])  # columns are eigenvectors
    assert check_eigenbasis(P, N, Out(), ctx=ctx, save_as="P") == 1 and len(ctx["P"]) == 2
    T = matrix(QQ, [[2, 1], [0, 3]])  # eigenvectors (1, 0) and (1, 1): the rows of Q are not eigenvectors
    Q = matrix(QQ, [[1, 1], [0, 1]])
    assert check_eigenbasis(Q, T, Out()) == 1
    out = Out()
    assert check_eigenbasis(Q.T, T, out) == 1 and codes(out) == ["FORMAT_ALT"]
    assert check_eigenbasis(matrix.identity(3), M, Out()) == 0


def test_value_set_and_latex():
    a = var("a")
    assert value_set([a == 0, "1/2"]) == frozenset({QQ(0), QQ(1) / 2})
    assert to_latex(matrix(QQ, [[1, 2]])) == r"\left(\begin{array}{rr}" + "\n1 & 2\n" + r"\end{array}\right)"
    assert to_latex("a_b") == r"\text{a\_b}"
    assert to_latex(SR(1) / 2) == r"\frac{1}{2}"


def test_vector_and_orthogonal_basis():
    assert check_vector([1, 2, 3], vector(QQ, [1, 2, 3]), Out()) == 1
    out = Out()
    assert check_vector((1, 2), [1, 2, 3], out) == 0 and out.notes
    U = matrix(QQ, [[1, 1, 0, 1], [1, 0, 1, 1], [0, 1, 1, 0]]).row_space()
    gs = matrix(QQ, [[1, 1, 0, 1], [1, 0, 1, 1], [0, 1, 1, 0]]).gram_schmidt()[0].rows()
    assert check_orthogonal_basis(gs, U, Out()) == 1
    out = Out()
    assert check_orthogonal_basis(matrix(QQ, gs).T, U, out) == 1 and codes(out) == ["FORMAT_ALT"]
    out = Out()
    assert check_orthogonal_basis([[1, 1, 0, 1], [1, 0, 1, 1], [0, 1, 1, 0]], U, out) == 0 and out.notes
    assert check_orthogonal_basis(gs[:2], U, Out()) == 0
    assert check_orthogonal_basis([v / v.norm() for v in gs], U, Out(), unit=True) == 1
    assert check_orthogonal_basis(gs, U, Out(), unit=True) == 0


def test_exact_number():
    k = sqrt(QQ(61) / 2)
    assert check_exact_number(sqrt(Integer(122)) / 2, k, Out()) == 1
    assert check_exact_number("sqrt(122)/2", k, Out()) == 1
    for dec in (float(k), RR(k), SR(float(k))):
        out = Out()
        assert check_exact_number(dec, k, out) == 0 and codes(out) == ["FORMAT_ALT"]
    assert check_exact_number(float(k), k, Out(), allow_decimal=True) == 1
    assert check_exact_number(QQ(61) / 2, k, Out()) == 0
    with pytest.raises(Format):
        check_exact_number([1], k, Out())
