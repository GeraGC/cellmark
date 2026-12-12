"""Exact checks for SageMath: vectors, matrices, bases, subspaces, polynomials, eigen data, over QQ.

Injected when the config's grader "libs" include "sage" (the default for Sage kernels). Names are imported
locally from sage.all, so a student who overwrote QQ, vector or x in the notebook doesn't break the checks.
Non-unique answers (bases, eigenvectors...) are checked by their properties, never against a single key.
"""
if "__cellmark_injected__" not in globals():
    from cellmark.graderlib.runtime import *  # noqa: F403
    from cellmark.graderlib.checks_py import *  # noqa: F403

from sage.all import AA, QQ, SR, ZZ, VectorSpace, latex as _sage_latex, matrix, vector  # noqa: E402
from sage.modules.free_module import FreeModule_generic as _ModT  # noqa: E402
from sage.rings.polynomial.polynomial_element import Polynomial as _PolyT  # noqa: E402
from sage.structure.element import Matrix as _MatT, Vector as _VecT  # noqa: E402
from sage.structure.factorization import Factorization as _FactT  # noqa: E402
from sage.structure.parent import Parent as _ParentT  # noqa: E402


def _sage_latex_hook(x):
    if isinstance(x, (str, Latex)):
        return None  # plain strings: runtime's \text{...}
    try:
        return str(_sage_latex(x))
    except Exception:  # noqa: BLE001
        return None


register_latex(_sage_latex_hook)


# ---------------------------------------------------------------- reading answers
def is_vector(x):
    return isinstance(x, _VecT)


def is_matrix(x):
    return isinstance(x, _MatT)


def is_space(x):
    return isinstance(x, _ModT)


def scalar(x):
    """x as a rational number, or None if x is not a rational number."""
    if isinstance(x, (str, bool, list, tuple, dict, set, frozenset)) or is_vector(x) or is_matrix(x) or is_space(x):
        return None
    try:
        return QQ(x)
    except Exception:  # noqa: BLE001
        return None


def as_vector(x):
    """One vector over QQ: a vector, a list/tuple of numbers, or a 1-row / 1-column matrix."""
    if is_vector(x):
        try:
            return vector(QQ, x)
        except Exception:  # noqa: BLE001
            raise Format(msg("non_rational_entries"))
    if is_matrix(x) and (x.nrows() == 1 or x.ncols() == 1):
        try:
            return vector(QQ, x.list())
        except Exception:  # noqa: BLE001
            raise Format(msg("non_rational_entries"))
    if isinstance(x, (list, tuple)) and len(x) > 0 and all(scalar(e) is not None for e in x):
        return vector(QQ, [scalar(e) for e in x])
    raise Format(msg("not_a_vector", x=short(x)))


def as_vectors(x, cols=False):
    """A list of vectors from: a list/tuple of vectors, a matrix (rows; columns if cols), a subspace (its basis),
    or a single vector."""
    if isinstance(x, str):
        raise Format(msg("is_a_string"))
    if isinstance(x, dict):
        raise Format(msg("is_a_dict"))
    if is_space(x):
        return [vector(QQ, b) for b in x.basis()]
    if is_matrix(x):
        try:
            A = matrix(QQ, x)
        except Exception:  # noqa: BLE001
            raise Format(msg("non_rational_entries"))
        return A.columns() if cols else A.rows()
    try:
        return [as_vector(x)]
    except Format:
        pass
    if isinstance(x, _ParentT):  # a ring or space object: list() may never end
        raise Format(msg("not_a_vector_list", x=short(x)))
    try:
        items = list(x)
    except Exception:  # noqa: BLE001
        raise Format(msg("not_a_vector_list", x=short(x)))
    return [as_vector(e) for e in items]


def as_matrix(x):
    """A matrix over QQ from a matrix or a list of rows."""
    if isinstance(x, str):
        raise Format(msg("is_a_string"))
    if is_matrix(x):
        try:
            return matrix(QQ, x)
        except Exception:  # noqa: BLE001
            raise Format(msg("non_rational_entries"))
    if isinstance(x, (list, tuple)) and x and all(is_vector(r) or isinstance(r, (list, tuple)) for r in x):
        try:
            return matrix(QQ, [list(r) for r in x])
        except Exception:  # noqa: BLE001
            pass
    raise Format(msg("not_a_matrix", x=short(x)))


def check_vector(x, key, out, wrong_note=None):
    """A vector equal to key (a list, tuple, or 1-row/1-column matrix is read as a vector)."""
    v, k = as_vector(x), vector(QQ, key)
    if len(v) != len(k):
        out.note(msg("vector_size", n=len(k)))
        return 0
    if v == k:
        return 1
    out.note(msg("wrong_vector") if wrong_note is None else wrong_note)
    return 0


# ---------------------------------------------------------------- spaces and bases
def subspace(vs, n):
    return VectorSpace(QQ, n).subspace(vs)


def same_space(S, T):
    return S.degree() == T.degree() and S.dimension() == T.dimension() and all(b in T for b in S.basis())


def as_qq_space(x):
    return subspace([vector(QQ, b) for b in x.basis()], x.degree())


def basis_problem(vs, T):
    """None if vs is a basis of T, otherwise the reason (for the student)."""
    n, d = T.degree(), T.dimension()
    if any(len(v) != n for v in vs):
        return msg("vector_size", n=n)
    if len(vs) != d:
        return msg("basis_count", k=len(vs), d=d)
    if matrix(QQ, vs).rank() < len(vs):
        return msg("not_independent")
    if not all(v in T for v in vs):
        return msg("not_in_space")
    return None


def check_basis(x, T, out, ctx=None, save_as=None):
    """A basis of the subspace T. The space itself, or a matrix with the vectors as columns: FORMAT_ALT."""
    if is_space(x):
        if x.degree() == T.degree() and same_space(as_qq_space(x), T):
            out.flag("FORMAT_ALT", msg("space_given"))
            if ctx is not None and save_as:
                ctx[save_as] = [vector(QQ, b) for b in x.basis()]
            return 1
        out.note(msg("wrong_space"))
        return 0
    reason = None
    for cols in ([False, True] if is_matrix(x) else [False]):
        vs = as_vectors(x, cols)
        r = basis_problem(vs, T)
        if r is None:
            if cols:
                out.flag("FORMAT_ALT", msg("columns_given"))
            if ctx is not None and save_as:
                ctx[save_as] = vs
            return 1
        reason = reason or r
    out.note(reason)
    return 0


def check_orthogonal_basis(x, T, out, unit=False, ctx=None, save_as=None):
    """An orthogonal basis of T, for the standard dot product, in any format check_basis accepts.
    unit: the vectors must also have norm 1 (an orthonormal basis; entries may be exact square roots)."""
    if unit:  # orthonormal vectors may have irrational entries: read them over SR
        if isinstance(x, (str, dict)):
            raise Format(msg("not_a_vector_list", x=short(x)))
        try:
            vs = matrix(SR, x).rows() if is_matrix(x) else [vector(SR, list(v)) for v in list(x)]
        except Exception:  # noqa: BLE001
            raise Format(msg("not_a_vector_list", x=short(x)))
        if any(len(v) != T.degree() for v in vs):
            out.note(msg("vector_size", n=T.degree()))
            return 0
        if not all(bool((v * v - 1).simplify_full().is_zero()) for v in vs):
            out.note(msg("not_unit"))
            return 0
        if any(not bool((vs[i] * vs[j]).simplify_full().is_zero()) for i in range(len(vs))
               for j in range(i + 1, len(vs))):
            out.note(msg("not_orthogonal"))
            return 0
        try:  # the space they span: divide each vector by a nonzero entry, to make it rational
            rat = []
            for v in vs:
                for c in v:
                    if not c.is_zero():
                        rat.append(vector(QQ, [AA(e / c) for e in v]))
                        break
        except Exception:  # noqa: BLE001
            raise Format(msg("non_rational_entries"))
        r = basis_problem(rat, T)
        if r is not None:
            out.note(r)
            return 0
        if ctx is not None and save_as:
            ctx[save_as] = vs
        return 1
    sub = Out()
    if check_basis(x, T, sub) < 1:
        out.notes += sub.notes
        out.flags += sub.flags
        return 0
    vs = [vector(QQ, b) for b in x.basis()] if is_space(x) else None
    if vs is None:
        cols = any(f["code"] == "FORMAT_ALT" for f in sub.flags) and is_matrix(x)
        vs = as_vectors(x, cols)
    if any(vs[i] * vs[j] != 0 for i in range(len(vs)) for j in range(i + 1, len(vs))):
        out.note(msg("not_orthogonal"))
        return 0
    out.flags += sub.flags
    if ctx is not None and save_as:
        ctx[save_as] = vs
    return 1


def check_span(x, T, out):
    """Generators (or a subspace, or a matrix) spanning exactly T."""
    n = T.degree()
    if is_space(x):
        if x.degree() == n and same_space(as_qq_space(x), T):
            return 1
        out.note(msg("wrong_space"))
        return 0
    for cols in ([False, True] if is_matrix(x) else [False]):
        vs = as_vectors(x, cols)
        if all(len(v) == n for v in vs) and same_space(subspace(vs, n), T):
            if cols:
                out.flag("FORMAT_ALT", msg("columns_given"))
            return 1
    out.note(msg("wrong_span"))
    return 0


def complete_basis(B, n):
    """B completed with canonical vectors to a basis of QQ^n."""
    res = [vector(QQ, b) for b in B]
    for i in range(n):
        e = vector(QQ, [1 if j == i else 0 for j in range(n)])
        if matrix(QQ, res + [e]).rank() > len(res):
            res.append(e)
    return res


def gens_latex(T):
    return ", ".join(str(_sage_latex(b)) for b in T.basis())


# ---------------------------------------------------------------- matrices
def check_matrix(x, key, out, wrong_note=None):
    X, K = as_matrix(x), matrix(QQ, key)
    if X.dimensions() != K.dimensions():
        if X.dimensions() == K.dimensions()[::-1] and X.T == K:
            out.note(msg("transposed"))
        else:
            out.note(msg("matrix_shape", r=K.nrows(), c=K.ncols()))
        return 0
    if X == K:
        return 1
    out.note(msg("wrong_matrix") if wrong_note is None else wrong_note)
    return 0


def check_generalized_inverse(x, A, out):
    """Any G with A·G·A = A."""
    G, A = as_matrix(x), matrix(QQ, A)
    if G.dimensions() != (A.ncols(), A.nrows()):
        out.note(msg("matrix_shape", r=A.ncols(), c=A.nrows()))
        return 0
    if A * G * A == A:
        return 1
    out.note(msg("not_a_generalized_inverse"))
    return 0


def value_set(x):
    """A set of rationals from numbers, strings, lists, dicts or ``a == 2`` solutions."""
    def conv(e):
        if isinstance(e, str):
            e = SR(e.strip())
        q = scalar(e)
        if q is None:
            raise Format(msg("not_a_number", x=short(e)))
        return q
    return frozenset(as_number_set(x, conv))


# ---------------------------------------------------------------- exact numbers
def is_decimal(x):
    """True for floating-point numbers: Python/numpy floats, Sage reals, symbolic expressions with decimals."""
    if isinstance(x, float):
        return True
    if hasattr(x, "is_exact") and hasattr(x, "variables"):  # symbolic expression
        try:
            return not x.is_exact()
        except Exception:  # noqa: BLE001  (expressions holding Python floats fail here)
            return True
    try:
        return not x.parent().is_exact()
    except Exception:  # noqa: BLE001
        return False


def same_number(a, b):
    """Exact equality of two real numbers, also for algebraic expressions: sqrt(61/2) == sqrt(122)/2."""
    try:
        return AA(a) == AA(b)
    except Exception:  # noqa: BLE001
        pass
    try:
        return bool((SR(a) - SR(b)).simplify_full().is_zero())
    except Exception:  # noqa: BLE001
        return False


def check_exact_number(x, key, out, allow_decimal=False, rel_tol=1e-9, wrong_note=None):
    """An exact real number: a rational, or an expression such as 3*sqrt(1/2) or sqrt(2)/2; strings are read.
    A decimal close to the key scores 0 with a note and FORMAT_ALT (1 with allow_decimal)."""
    if isinstance(x, str):
        try:
            x = SR(x.strip().strip("'\""))
        except Exception:  # noqa: BLE001
            raise Format(msg("not_a_number", x=short(x)))
    if isinstance(x, (bool, list, tuple, dict, set, frozenset)) or is_vector(x) or is_matrix(x):
        raise Format(msg("not_a_number", x=short(x)))
    try:
        fx, fk = float(x), float(key)
    except Exception:  # noqa: BLE001
        raise Format(msg("not_a_number", x=short(x)))
    near = abs(fx - fk) <= rel_tol * max(1.0, abs(fk))
    if is_decimal(x):
        if near:
            out.flag("FORMAT_ALT", msg("decimal_value"))
            if allow_decimal:
                return 1
            out.note(msg("exact_value_asked"))
            return 0
    elif near and same_number(x, key):
        return 1
    out.note(msg("not_close") if wrong_note is None else wrong_note)
    return 0


# ---------------------------------------------------------------- polynomials
def poly_coeffs(x):
    """Coefficients (constant first) of a polynomial: polynomial ring element, symbolic expression or
    equation in one variable, Factorization, or a string."""
    if isinstance(x, str):
        try:
            x = SR(x)
        except Exception:  # noqa: BLE001
            raise Format(msg("not_a_polynomial", x=short(x)))
    if isinstance(x, _FactT):
        x = x.expand()
    if isinstance(x, _PolyT):
        try:
            return [QQ(c) for c in x.list()]
        except Exception:  # noqa: BLE001
            raise Format(msg("non_rational_entries"))
    if hasattr(x, "variables") and hasattr(x, "polynomial"):
        if x.is_relational():
            x = x.lhs() - x.rhs()
        if len(x.variables()) != 1:
            raise Format(msg("one_variable"))
        try:
            return [QQ(c) for c in x.polynomial(QQ).list()]
        except Exception:  # noqa: BLE001
            raise Format(msg("not_a_polynomial", x=short(x)))
    raise Format(msg("not_a_polynomial", x=short(x)))


def check_polynomial(x, key, out, sign_free=False):
    """Same polynomial in any variable, expanded or factored. sign_free: -p is accepted too."""
    c = poly_coeffs(x)
    k = poly_coeffs(key)
    if c == k:
        return 1
    if c == [-a for a in k]:
        if sign_free:
            return 1
        out.note(msg("sign_changed"))
    else:
        out.note(msg("wrong_polynomial"))
    return 0


# ---------------------------------------------------------------- eigen data
def eigenspaces(M):
    """{eigenvalue: eigenspace} for the rational eigenvalues of M."""
    M = matrix(QQ, M)
    res = {}
    for lam, vs, _m in M.eigenvectors_right():
        try:
            lam = QQ(lam)
        except Exception:  # noqa: BLE001  (irrational eigenvalues are not handled here)
            continue
        res[lam] = subspace([vector(QQ, v) for v in vs], M.nrows())
    return res


def eigenvalue_of(v, M, eig=None):
    """The eigenvalue of v for M, or None."""
    M = matrix(QQ, M)
    if len(v) != M.nrows() or v == 0:
        return None
    w = M * v
    for lam in (eig or eigenspaces(M)):
        if w == lam * v:
            return lam
    return None


def is_eigenbasis(vs, M, eig=None):
    n = matrix(QQ, M).nrows()
    eig = eig or eigenspaces(M)
    return (len(vs) == n and all(len(v) == n for v in vs) and matrix(QQ, vs).rank() == n
            and all(eigenvalue_of(v, M, eig) is not None for v in vs))


def check_eigenvalues(x, M, out):
    """Eigenvalues with or without multiplicities; also roots() format [(value, mult)] and ``x == 2``."""
    M = matrix(QQ, M)
    key = sorted(QQ(lam) for lam in M.eigenvalues())
    if isinstance(x, dict):
        items = list(x.keys())
    elif isinstance(x, (list, tuple, set, frozenset)) or is_vector(x):
        items = list(x)
    else:
        raise Format(msg("not_a_list", x=short(x)))
    vals = []
    for e in items:
        if isinstance(e, (list, tuple)) and len(e) == 2 and scalar(e[0]) is not None \
                and scalar(e[1]) is not None and scalar(e[1]) in ZZ and scalar(e[1]) > 0:
            vals += [scalar(e[0])] * int(scalar(e[1]))
            continue
        if hasattr(e, "is_relational") and e.is_relational():
            e = e.rhs()
        s = scalar(e)
        if s is None:
            raise Format(msg("unrecognised_item", x=short(e)))
        vals.append(s)
    if sorted(vals) == key:
        return 1
    if len(set(vals)) == len(vals) and set(vals) == set(key):
        return 1
    out.note(msg("eigenvalues_are", values=", ".join(str(v) for v in key)))
    return 0


def _pair_label(y):
    return isinstance(y, (list, tuple)) and len(y) in (2, 3) and scalar(y[0]) is not None and scalar(y[1]) is None


def walk_vectors(x):
    """[(label or None, vector)] from any nesting: eigenvectors_right() output, dicts, pairs, lists, matrices."""
    res = []

    def walk(y, lab):
        if isinstance(y, str):
            raise Format(msg("contains_strings"))
        if is_vector(y):
            res.append((lab, as_vector(y)))
        elif is_space(y):
            res.extend((lab, vector(QQ, b)) for b in y.basis())
        elif is_matrix(y):
            res.extend((lab, r) for r in matrix(QQ, y).rows())
        elif isinstance(y, dict):
            for k, w in y.items():
                walk(w, scalar(k))
        elif isinstance(y, (list, tuple)):
            if _pair_label(y):
                walk(y[1], scalar(y[0]))  # (eigenvalue, vectors[, multiplicity])
            elif y and all(scalar(e) is not None for e in y):
                res.append((lab, as_vector(list(y))))
            else:
                for e in y:
                    walk(e, lab)
        elif scalar(y) is None:
            raise Format(msg("unrecognised_item", x=short(y)))
    walk(x, None)
    return res


def walk_spaces(x):
    """[(label or None, subspace)] from eigenspaces_right() output, kernels, generators, dicts..."""
    res = []

    def vecish(e):
        return is_vector(e) or (isinstance(e, (list, tuple)) and len(e) > 0 and all(scalar(z) is not None for z in e))

    def walk(y, lab):
        if isinstance(y, str):
            raise Format(msg("contains_strings"))
        if is_space(y):
            res.append((lab, as_qq_space(y)))
        elif is_matrix(y):
            res.append((lab, matrix(QQ, y).row_space()))
        elif is_vector(y):
            res.append((lab, subspace([as_vector(y)], len(y))))
        elif isinstance(y, dict):
            for k, w in y.items():
                walk(w, scalar(k))
        elif isinstance(y, (list, tuple)):
            if _pair_label(y):
                walk(y[1], scalar(y[0]))
            elif y and all(scalar(e) is not None for e in y):
                v = as_vector(list(y))
                res.append((lab, subspace([v], len(v))))
            elif y and all(vecish(e) for e in y):
                vs = [as_vector(e if is_vector(e) else list(e)) for e in y]
                if len(set(len(v) for v in vs)) != 1:
                    raise Format(msg("different_sizes"))
                res.append((lab, subspace(vs, len(vs[0]))))
            else:
                for e in y:
                    walk(e, lab)
        elif scalar(y) is None:
            raise Format(msg("unrecognised_item", x=short(y)))
    walk(x, None)
    return res


def _score_eigvecs(lv, M, eig):
    bad = [v for _, v in lv if eigenvalue_of(v, M, eig) is None]
    if bad:
        return 0, [msg("not_eigenvectors", vectors=", ".join(str(tuple(v)) for v in bad[:3]))]
    mis = [(lab, v) for lab, v in lv if lab is not None and eigenvalue_of(v, M, eig) != lab]
    if mis:
        return 0, [msg("wrong_eigenvalue_label", items=", ".join("%s: %s" % (lab, tuple(v)) for lab, v in mis[:3]))]
    n = matrix(QQ, M).nrows()
    missing = [lam for lam, E in eig.items()
               if not same_space(subspace([v for _, v in lv if eigenvalue_of(v, M, eig) == lam], n), E)]
    if missing:
        return QQ(len(eig) - len(missing)) / len(eig), [
            msg("missing_eigenvectors", values=", ".join(str(lam) for lam in missing))]
    return 1, []


def check_eigenvectors(x, M, out):
    """Eigenvectors in any nesting, all must be eigenvectors (with the right labels when labelled).
    Score: fraction of the eigenspaces they span. A matrix is also read by columns (FORMAT_ALT)."""
    eig = eigenspaces(M)
    tries = [walk_vectors(x)]
    if is_matrix(x):
        tries.append([(None, c) for c in matrix(QQ, x).columns()])
    if not tries[0]:
        raise Format(msg("no_vectors_found"))
    best = None
    for t, lv in enumerate(tries):
        s, notes = _score_eigvecs(lv, M, eig)
        if best is None or s > best[0]:
            best = (s, notes, t)
    s, notes, t = best
    if t == 1:
        out.flag("FORMAT_ALT", msg("columns_given"))
    for n in notes:
        out.note(n)
    return s


def check_eigenspaces(x, M, out):
    """Eigenspaces in any format. Score: fraction found; 0 if a wrong one is given."""
    eig = eigenspaces(M)
    ls = walk_spaces(x)
    if not ls:
        raise Format(msg("no_subspaces_found"))
    found, wrong, mislab = set(), 0, []
    for lab, S in ls:
        lam = next((lam for lam, E in eig.items() if same_space(S, E)), None)
        if lam is None:
            wrong += 1
        elif lab is not None and lab != lam:
            mislab.append(lab)
        else:
            found.add(lam)
    if wrong:
        out.note(msg("not_eigenspace"))
        return 0
    if mislab:
        out.note(msg("wrong_eigenspace_label"))
        return 0
    missing = [lam for lam in eig if lam not in found]
    if missing:
        out.note(msg("missing_eigenspaces", values=", ".join(str(lam) for lam in missing)))
    return QQ(len(found)) / len(eig)


def check_eigenbasis(x, M, out, ctx=None, save_as=None):
    """A basis of eigenvectors of M. A matrix is read by columns (rows: FORMAT_ALT).
    With ctx and save_as, the basis read is stored in ctx[save_as] for later checks."""
    M = matrix(QQ, M)
    eig = eigenspaces(M)
    n = M.nrows()
    reason = None
    for cols in ([True, False] if is_matrix(x) else [False]):
        vs = as_vectors(x, cols)
        r = basis_problem(vs, VectorSpace(QQ, n))
        if r is None:
            bad = [v for v in vs if eigenvalue_of(v, M, eig) is None]
            if not bad:
                if ctx is not None and save_as:
                    ctx[save_as] = vs
                if is_matrix(x) and not cols:
                    out.flag("FORMAT_ALT", msg("rows_given"))
                return 1
            r = msg("not_eigenvectors", vectors=", ".join(str(tuple(v)) for v in bad[:3]))
        reason = reason or r
    out.note(reason)
    return 0

