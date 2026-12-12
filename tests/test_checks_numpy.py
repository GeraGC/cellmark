import pytest

np = pytest.importorskip("numpy")

from cellmark.graderlib.api_numpy import (  # noqa: E402
    Format,
    Out,
    as_vector_np,
    check_array,
    check_eigenvector_matrix,
    check_solution,
    check_values,
    eigenvalue_of,
)

M = np.array([[4, 1, 1], [1, 4, 1], [1, 1, 4]], float)


def test_vector_from_column():
    out = Out()
    assert as_vector_np([[1], [2]], out).tolist() == [1, 2]
    assert out.flags[0]["code"] == "FORMAT_ALT"
    with pytest.raises(Format):
        as_vector_np("1 2", Out())


def test_check_solution_any_solution():
    A = np.array([[1, 1], [2, 2]], float)
    b = np.array([2, 4], float)
    assert check_solution([2, 0], A, b, Out()) == 1
    assert check_solution([0, 2], A, b, Out()) == 1
    out = Out()
    assert check_solution([1, 0], A, b, out) == 0 and out.notes
    out = Out()
    assert check_solution([1, 0, 0], A, b, out) == 0 and "size" in out.notes[0]


def test_check_values_multiplicities():
    key = [6, 3, 3]
    assert check_values([3, 6, 3], key, Out()) == 1
    assert check_values({6.0, 3.0}, key, Out()) == 1
    assert check_values([6, 3], key, Out(), multiplicities="required") == 0
    assert check_values([6, 3, 1], key, Out()) == 0
    assert check_values(np.linalg.eigvals(M), key, Out()) == 1


def test_eigenvector_matrix_rows_and_ctx():
    P = np.linalg.eigh(M)[1]
    ctx = {}
    assert check_eigenvector_matrix(P, M, Out(), ctx=ctx, save_as="P") == 1 and len(ctx["P"]) == 3
    out = Out()
    assert check_eigenvector_matrix(P.T, M, out) == 1 and out.flags[0]["code"] == "FORMAT_ALT"
    out = Out()
    assert check_eigenvector_matrix(np.eye(3), M, out) == 0 and out.notes
    assert eigenvalue_of([1, 1, 1], M) == pytest.approx(6)
    assert eigenvalue_of([1, 0, 0], M) is None


def test_check_array_transposed():
    out = Out()
    assert check_array([[1, 2, 3]], [[1], [2], [3]], out) == 0 and out.notes == ["This is the transposed matrix."]
