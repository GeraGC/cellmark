"""Numerical checks with numpy: arrays, solutions of systems, eigenvalues and eigenvectors, all with tolerances.

Injected when the config's grader "libs" include "numpy".
"""
if "__cellmark_injected__" not in globals():
    from cellmark.graderlib.runtime import *  # noqa: F403
    from cellmark.graderlib.checks_py import *  # noqa: F403

import numpy as _np

RTOL, ATOL = 1e-6, 1e-8


def as_array(x, dtype=float):
    """A numpy array from an array, a (nested) list/tuple of numbers, or a number."""
    if isinstance(x, (str, dict, set, frozenset)):
        raise Format(msg("is_a_string") if isinstance(x, str) else msg("not_a_matrix", x=short(x)))
    try:
        a = _np.array(x, dtype=dtype)
    except Exception:  # noqa: BLE001
        raise Format(msg("not_a_matrix", x=short(x)))
    if a.dtype == object:
        raise Format(msg("not_a_matrix", x=short(x)))
    return a


def as_vector_np(x, out):
    """A 1-D array; a 1xn or nx1 matrix is accepted with FORMAT_ALT."""
    a = as_array(x, complex if _has_complex(x) else float)
    if a.ndim == 2 and 1 in a.shape:
        out.flag("FORMAT_ALT", msg("column_given"))
        a = a.reshape(-1)
    if a.ndim != 1:
        raise Format(msg("not_a_vector", x=short(x)))
    return a


def _has_complex(x):
    try:
        return _np.iscomplexobj(_np.array(x))
    except Exception:  # noqa: BLE001
        return False


def _fmt_num(z):
    z = complex(z)
    if abs(z.imag) < 1e-12:
        return "%.6g" % z.real
    return "%.6g%+.6gi" % (z.real, z.imag)


def fmt_vector(v):
    """A vector as text for notes: (4, 1, -0.5)."""
    return "(" + ", ".join(_fmt_num(z) for z in _np.asarray(v).reshape(-1)) + ")"


def allclose(a, b, rtol=RTOL, atol=ATOL):
    a, b = _np.asarray(a), _np.asarray(b)
    return a.shape == b.shape and bool(_np.allclose(a, b, rtol=rtol, atol=atol))


def check_array(x, key, out, rtol=RTOL, atol=ATOL, wrong_note=None):
    a, k = as_array(x), _np.asarray(key, dtype=float)
    if a.shape != k.shape:
        if a.T.shape == k.shape and allclose(a.T, k, rtol, atol):
            out.note(msg("transposed"))
        else:
            out.note(msg("wrong_size", expected="x".join(str(s) for s in k.shape)))
        return 0
    if allclose(a, k, rtol, atol):
        return 1
    out.note(msg("wrong_matrix") if wrong_note is None else wrong_note)
    return 0


def check_solution(x, A, b, out, rtol=RTOL, atol=ATOL):
    """Any solution of A x = b (non-unique answers are checked by their property)."""
    v = as_vector_np(x, out)
    A = _np.asarray(A, dtype=float)
    if v.shape[0] != A.shape[1]:
        out.note(msg("wrong_size", expected=A.shape[1]))
        return 0
    if allclose(A @ v, _np.asarray(b, dtype=float), rtol, atol):
        return 1
    out.note(msg("not_a_solution"))
    return 0


def check_values(x, key, out, multiplicities="optional", rtol=RTOL, atol=ATOL, wrong_note=None):
    """A list of numbers in any order (e.g. eigenvalues). multiplicities: "optional", "required" or "ignored"."""
    if isinstance(x, dict):
        x = list(x.keys())
    vals = as_vector_np(list(x) if isinstance(x, (set, frozenset)) else x, out)
    key = _np.sort_complex(_np.asarray(key, dtype=complex))
    vals = _np.sort_complex(vals.astype(complex))

    def distinct(arr):
        res = []
        for v in arr:
            if not any(abs(v - w) <= atol + rtol * abs(w) for w in res):
                res.append(v)
        return _np.array(res)
    ok_full = vals.shape == key.shape and allclose(vals, key, rtol, atol)
    dv, dk = distinct(vals), distinct(key)
    ok_distinct = len(dv) == len(vals) and dv.shape == dk.shape and allclose(dv, dk, rtol, atol)
    if ok_full and multiplicities != "ignored":
        return 1
    if multiplicities == "ignored" and dv.shape == dk.shape and allclose(dv, dk, rtol, atol):
        return 1
    if ok_distinct and multiplicities == "optional":
        return 1
    out.note(msg("eigenvalues_are", values=", ".join(_fmt_num(v) if abs(v.imag) >= atol else "%.6g" % v.real
                                                       for v in key)) if wrong_note is None else wrong_note)
    return 0


def eigenvalue_of(v, M, rtol=RTOL, atol=ATOL):
    """The eigenvalue of v for M, or None if v is not an eigenvector."""
    v, M = _np.asarray(v, dtype=complex), _np.asarray(M, dtype=complex)
    if v.shape[0] != M.shape[0] or _np.allclose(v, 0, atol=atol):
        return None
    w = M @ v
    i = int(_np.argmax(abs(v)))
    lam = w[i] / v[i]
    return lam if _np.allclose(w, lam * v, rtol=rtol, atol=atol * max(1.0, float(_np.max(abs(v))))) else None


def eigenbasis_problem(vs, M, rtol=RTOL, atol=ATOL):
    """None if the vectors are a basis of eigenvectors of M, otherwise the reason (for the student)."""
    n = _np.asarray(M).shape[0]
    if any(len(v) != n for v in vs):
        return msg("vector_size", n=n)
    if len(vs) != n:
        return msg("basis_count", k=len(vs), d=n)
    if _np.linalg.matrix_rank(_np.array(vs, dtype=complex).T, tol=1e-9) < n:
        return msg("not_independent")
    bad = [v for v in vs if eigenvalue_of(v, M, rtol, atol) is None]
    if bad:
        return msg("not_eigenvectors", vectors=", ".join(fmt_vector(b) for b in bad[:3]))
    return None


def check_eigenvector_matrix(x, M, out, ctx=None, save_as=None, rtol=RTOL, atol=ATOL):
    """A matrix whose columns are a basis of eigenvectors of M (rows accepted with FORMAT_ALT).

    With ctx and save_as, the basis read (as a list of vectors) is stored in ctx[save_as] for later checks.
    """
    a = as_array(x, complex if _has_complex(x) else float)
    if a.ndim != 2 or a.shape[0] != a.shape[1]:
        raise Format(msg("not_a_matrix", x=short(x)))
    reason = None
    for cols in (True, False):
        vs = list(a.T) if cols else list(a)
        r = eigenbasis_problem(vs, M, rtol, atol)
        if r is None:
            if not cols:
                out.flag("FORMAT_ALT", msg("rows_given"))
            if ctx is not None and save_as:
                ctx[save_as] = vs
            return 1
        reason = reason or r
    out.note(reason)
    return 0
