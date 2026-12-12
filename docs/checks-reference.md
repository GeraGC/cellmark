# Check library reference

Every function a grader can use, by library. Library functions follow these conventions:

- **Checks** (`check_*`) take the student's value and `out`, return a score in [0, 1], add a note when the
  answer is wrong, and raise `Format` when they can't read it.
- **Readers** (`as_*`) turn the usual formats into one type, or raise `Format`.
- `wrong_note` replaces the note given for a wrong answer (`None` keeps the default one, `""` gives none).
- `ctx=..., save_as="name"` stores what was read (a basis, as a list of vectors) in `ctx["name"]`, for
  carry-forward in later checks.

`FORMAT_ALT` means "accepted, flagged for a glance". The flags are listed in [grader-cell.md](grader-cell.md#flags).

## Runtime (always available)

| Name | What it does |
|---|---|
| `check(part, sub, var, fn=None, key=None, manual=False, params_dependent=False, label=None)` | Declares one subpart. See [grader-cell.md](grader-cell.md#what-a-grader-contains). |
| `Check` | The class `check()` returns. |
| `Out` | What a check reports besides its score: `.note()`, `.flag()`, `.key`, `.own`, `.own_key`, `.shown`, and the lists `.notes` and `.flags`. `Out()` (no arguments) makes a scratch one, to re-check with other data without reporting it. |
| `Format(message)` | Raise it for an answer in a format the check can't read: score 0, `FORMAT` flag. |
| `Latex(s)` | A string that is already LaTeX: shown as it is. |
| `to_latex(x)` | LaTeX for any object: Sage's `latex()` for Sage objects, matrices for numpy arrays, `\text{}` for strings. |
| `example(x)` | A key shown as an example ("e.g. ...") for answers that are not unique. |
| `register_latex(fn)` | Adds a LaTeX renderer: `fn(x)` returns a string, or `None` to pass. |
| `msg(msg_id, **kw)` | A library message in the exam's language, with placeholders filled. |
| `MESSAGES` | The message catalogue (English defaults, replaced by the exam language's `grader` section). |
| `is_blank(v)` | `None`, `""`, or an empty list, tuple, set or dict. Blank answers never reach a check. |
| `short(x, n=60)`, `safe_repr(x)`, `trunc(s, n=MAXLEN)` | Safe, shortened representations of student objects (for notes and flags). |
| `MAXLEN` | Maximum length of stored representations (6000). |
| `run_checks`, `cellmark_main`, `summary_text`, `emit`, `MIME`, `PAYLOAD_VERSION` | Internals of the grader cell. A grader doesn't call them. |

## checks_py (always available)

Plain Python. It also accepts numpy and Sage numbers.

| Name | Accepts | Score and notes |
|---|---|---|
| `as_int(x)` | int, integral float or rational, numeric string (`"3"`), numpy or Sage integer. Not `True`/`False`. | Reader. |
| `check_int(x, key, out, wrong_note=None)` | as `as_int` | 1 if equal; note "The expected value is …". |
| `as_float(x)` | numbers; strings with `.` or `,` as decimal mark | Reader. |
| `close(a, b, rel_tol=1e-6, abs_tol=1e-9)` | two numbers | `True`/`False` (`math.isclose`). |
| `check_number(x, key, out, rel_tol=1e-6, abs_tol=1e-9, wrong_note=None)` | as `as_float` | 1 if close to `key`. |
| `as_bool(x)` | `True`/`False`; 0/1; words in several languages (`"yes"`, `"no"`, `"t"`, `"f"`, `"sí"`, `"cert"`, `"fals"`, `"oui"`, `"ja"`...); numpy bools; Sage relations | Reader. |
| `TRUE_WORDS`, `FALSE_WORDS` | | The words `as_bool` accepts (lower case). |
| `bool_items(x, out)` | a list or tuple; a dict (its values, `FORMAT_ALT`); a vector; a string like `"True, False"` | List of `True`/`False`/`None` (`None`: unreadable item). |
| `check_bool_list(x, key, out, labels=None)` | as `bool_items` | Fraction of items right; note "Wrong for: …" with the labels. A wrong length or unreadable items also give `FORMAT`. |
| `check_bool_at(x, i, key, out, n=None)` | as `bool_items` | Item `i` only (when each item is a subpart). `n`: the expected length (`FORMAT` if different). |
| `normalize_word(w)` | any | Lower case, quotes stripped, spaces collapsed. |
| `as_choice(x, aliases)` | a word; `aliases = {"Consistent": ["c", "compatible", ...], ...}` | The canonical option, or `Format`. |
| `check_choice(x, key, out, aliases, wrong_note=None)` | as `as_choice` | 1 if it is the option `key`. |
| `check_word_list(x, key, out, aliases, labels=None)` | a list of words, or a string `"c, i, i"` | Fraction of items right. Unknown words and a wrong length give `FORMAT`. |
| `as_number_set(x, convert=as_float)` | a number, a list, tuple or set (nested ones are flattened), a dict (values), Sage solutions `x == 2` | A set of numbers. |
| `check_number_set(x, key, out, convert=as_float, wrong_note=None)` | as `as_number_set` | 1 if the same set (order and repetitions ignored). |

## checks_numpy (`"libs": ["numpy"]`)

Numerical checks, always with tolerances.

| Name | Accepts | Score and notes |
|---|---|---|
| `RTOL`, `ATOL` | | Default tolerances (1e-6, 1e-8). |
| `as_array(x, dtype=float)` | an array, a nested list or tuple of numbers, a number | Reader (no strings, dicts or ragged lists). |
| `as_vector_np(x, out)` | as `as_array`, 1-D; a 1×n or n×1 matrix (`FORMAT_ALT`) | Reader. |
| `fmt_vector(v)` | an array | Short text for notes: `(4, 1, -0.5)`. |
| `allclose(a, b, rtol=RTOL, atol=ATOL)` | two arrays | `True` if same shape and close. |
| `check_array(x, key, out, rtol, atol, wrong_note=None)` | as `as_array` | 1 if close; notes for a transposed matrix or a wrong size. |
| `check_solution(x, A, b, out, rtol, atol)` | a vector | 1 if `A @ x ≈ b`: **any** solution is right. |
| `check_values(x, key, out, multiplicities="optional", rtol, atol, wrong_note=None)` | a list, set, vector, or dict (keys) of numbers; complex numbers too | 1 if the same values in any order. `multiplicities`: `"optional"` (with or without repetitions), `"required"`, `"ignored"`. |
| `eigenvalue_of(v, M, rtol, atol)` | | The eigenvalue of `v`, or `None` if it is not an eigenvector. |
| `eigenbasis_problem(vs, M, rtol, atol)` | list of vectors | `None` if they are a basis of eigenvectors of `M`, otherwise the reason (a note). |
| `check_eigenvector_matrix(x, M, out, ctx=None, save_as=None, rtol, atol)` | a square matrix | 1 if its columns are a basis of eigenvectors. Rows are accepted too (`FORMAT_ALT`). `save_as` stores the basis. |

## checks_sage (`"libs": ["sage"]`, the default for Sage kernels)

Exact checks over QQ. These functions import their own Sage names, so a student who redefined `QQ`, `x` or
`vector` doesn't break them. They also bring `QQ`, `ZZ`, `SR`, `matrix`, `vector` and `VectorSpace` into the
grader's namespace.

### Reading answers

| Name | Accepts | Returns |
|---|---|---|
| `is_vector(x)`, `is_matrix(x)`, `is_space(x)` | any | type tests |
| `scalar(x)` | any | `x` as a rational number, or `None` |
| `as_vector(x)` | a vector; a list or tuple of numbers; a 1-row or 1-column matrix | a vector over QQ |
| `as_vectors(x, cols=False)` | a list or tuple of vectors (or of lists); a matrix (its rows, or columns if `cols`); a subspace (its basis); one vector | a list of vectors |
| `as_matrix(x)` | a matrix; a list of rows | a matrix over QQ |
| `is_decimal(x)` | any | `True` for floating-point numbers: Python and numpy floats, Sage reals, symbolic expressions holding decimals |
| `value_set(x)` | numbers, strings (`"1/2"`), lists, dicts, solutions `a == 2` | a frozenset of rationals |
| `poly_coeffs(x)` | a polynomial ring element; a symbolic expression or equation in one variable (any name); a `Factorization`; a string | coefficients, constant term first |

### Spaces and bases

| Name | Accepts | Score and notes |
|---|---|---|
| `subspace(vs, n)` | | The subspace of QQⁿ spanned by `vs`. |
| `same_space(S, T)` | | `True` if equal subspaces. |
| `as_qq_space(x)` | | A subspace over QQ (from one over another field). |
| `basis_problem(vs, T)` | | `None` if `vs` is a basis of `T`, otherwise the reason (a note). |
| `check_basis(x, T, out, ctx=None, save_as=None)` | as `as_vectors`; the subspace itself (`FORMAT_ALT`); a matrix with the vectors as columns (`FORMAT_ALT`) | 1 if a basis of `T`; notes for the wrong count, dependence, or vectors not in `T`. |
| `check_orthogonal_basis(x, T, out, unit=False, ctx=None, save_as=None)` | as `check_basis` | 1 if a basis of `T` whose vectors are pairwise orthogonal (standard dot product). `unit=True`: orthonormal, entries may be exact roots such as `sqrt(2)/2`. |
| `check_span(x, T, out)` | generators in any of those formats, a subspace | 1 if they span exactly `T`. |
| `complete_basis(B, n)` | | `B` completed with canonical vectors to a basis of QQⁿ. |
| `gens_latex(T)` | | LaTeX of a basis of `T`, comma separated (for keys like `\langle … \rangle`). |

### Vectors, matrices, numbers and polynomials

| Name | Accepts | Score and notes |
|---|---|---|
| `check_vector(x, key, out, wrong_note=None)` | as `as_vector` | 1 if equal; a note for a wrong size. |
| `check_exact_number(x, key, out, allow_decimal=False, rel_tol=1e-9, wrong_note=None)` | a rational, an exact expression (`3*sqrt(1/2)`, `sqrt(122)/2`), a string such as `"sqrt(2)/2"` | 1 if exactly `key`. A decimal close to `key` scores 0 with a note and `FORMAT_ALT` (1 with `allow_decimal`). |
| `same_number(a, b)` | | Exact equality of two real numbers, algebraic ones included. |
| `check_matrix(x, key, out, wrong_note=None)` | as `as_matrix` | 1 if equal; notes for a transposed matrix or a wrong size. |
| `check_generalized_inverse(x, A, out)` | as `as_matrix` | 1 for **any** G with A·G·A = A. |
| `check_polynomial(x, key, out, sign_free=False)` | as `poly_coeffs` | 1 if the same polynomial, in any variable, expanded or factored. `sign_free`: −p is accepted too (e.g. det(λI − A) vs det(A − λI)). |

### Eigenvalues, eigenvectors, eigenspaces

| Name | Accepts | Score and notes |
|---|---|---|
| `eigenspaces(M)` | | `{eigenvalue: eigenspace}` for the rational eigenvalues. |
| `eigenvalue_of(v, M, eig=None)` | | The eigenvalue of `v`, or `None`. (When both `numpy` and `sage` are loaded, this Sage version wins.) |
| `is_eigenbasis(vs, M, eig=None)` | | `True` if `vs` is a basis of eigenvectors. |
| `check_eigenvalues(x, M, out)` | list, tuple, set, vector or dict (keys); `roots()` output `[(value, mult)]`; solutions `x == 2` | 1 if the eigenvalues, with or without multiplicities. |
| `walk_vectors(x)` | any nesting: `eigenvectors_right()` output, dicts `{λ: vectors}`, pairs, lists, matrices (rows) | `[(label or None, vector)]` |
| `walk_spaces(x)` | `eigenspaces_right()` output, kernels, lists of generators, dicts, matrices (row space) | `[(label or None, subspace)]` |
| `check_eigenvectors(x, M, out)` | as `walk_vectors`; a matrix is also read by columns (`FORMAT_ALT`) | All must be eigenvectors (of the eigenvalue they are labelled with). Score: the fraction of eigenspaces they span. |
| `check_eigenspaces(x, M, out)` | as `walk_spaces` | Fraction of eigenspaces found; 0 if one given is not an eigenspace, or is labelled wrong. |
| `check_eigenbasis(x, M, out, ctx=None, save_as=None)` | as `as_vectors`; a matrix is read by columns (rows: `FORMAT_ALT`) | 1 if a basis of eigenvectors. `save_as` stores it. |

Irrational eigenvalues are outside these functions. Choose exam data with rational eigenvalues, or write that
check yourself (over `AA` or `QQbar`).

## Messages

Library notes use `msg()` ids, translated in `src/cellmark/i18n/<language>.json` (section `grader`). The
English text is in `runtime.MESSAGES`. To add a language, copy `en.json` and translate it. Your own notes are
plain strings in the exam's language.
