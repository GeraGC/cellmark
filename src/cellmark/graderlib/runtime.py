"""cellmark grader runtime.

This file is injected, together with the check libraries and the exam's grader, into the last cell of every
submission, and runs in the student's own kernel. It is plain Python (never preparsed, also in a Sage kernel)
and must stay compatible with Python 3.8. It is also importable as ``cellmark.graderlib.runtime``, for tests.

What a grader provides (see docs/grader-cell.md):

    CHECKS = [check(part, sub, var, fn, key=...), ...]   required
    params(student_id) -> dict                            optional: personalised data
    keys(params) -> anything                              optional: reference data, passed to every check

A check function is ``fn(value, keys, ctx, out) -> score in [0, 1]``. It may raise ``Format`` for an answer in a
format it doesn't recognise. ``out`` collects notes for the student, flags for the reviewer, and the key to show.
"""
import json as _json
import types as _types

MIME = "application/vnd.cellmark+json"
PAYLOAD_VERSION = 1
MAXLEN = 6000

__all__ = [
    "MIME", "MESSAGES", "Format", "Out", "Check", "Latex", "check", "msg", "to_latex", "register_latex",
    "example", "is_blank", "safe_repr", "short", "trunc", "run_checks", "cellmark_main", "emit",
]

# English defaults. At run time they are replaced by the "grader" section of the exam's locale catalogue
# (cellmark/i18n/<language>.json), passed in the settings.
MESSAGES = {
    "for_example": r"\text{e.g. }",
    "not_a_number": "not a number: {x}",
    "not_an_integer": "not an integer: {x}",
    "not_a_bool": "not True/False: {x}",
    "not_a_list": "not a list: {x}",
    "is_a_string": "it is a text string",
    "is_a_dict": "it is a dictionary",
    "dict_values_used": "dictionary instead of a list (its values were used, in order)",
    "list_length": "the list has {n} elements ({expected} expected)",
    "list_items_unrecognised": "some elements are not True/False",
    "expected_value": "The expected value is {key}.",
    "wrong_items": "Wrong for: {items}.",
    "missing_item": "Missing answer for item {i}.",
    "unknown_word": "not recognised: {x}",
    "not_a_vector": "not a vector: {x}",
    "not_a_matrix": "not a matrix: {x}",
    "not_a_vector_list": "not a list of vectors: {x}",
    "non_rational_entries": "entries are not rational numbers",
    "vector_size": "The vectors should have {n} components.",
    "basis_count": "There are {k} vectors, but the dimension of the space is {d}.",
    "not_independent": "The vectors are not linearly independent.",
    "not_in_space": "Some vector is not in the space.",
    "space_given": "the space was given instead of a basis",
    "columns_given": "vectors given as the columns of a matrix",
    "rows_given": "vectors given as the rows of a matrix",
    "wrong_space": "It is not the right subspace.",
    "wrong_span": "The vectors given don't span the right subspace.",
    "matrix_shape": "The matrix should be {r}x{c}.",
    "transposed": "This is the transposed matrix.",
    "wrong_matrix": "The matrix is not correct.",
    "not_a_polynomial": "not a polynomial: {x}",
    "one_variable": "the expression should have a single variable",
    "sign_changed": "Wrong sign.",
    "wrong_polynomial": "It is not the right polynomial.",
    "eigenvalues_are": "The eigenvalues are {values}.",
    "not_eigenvectors": "Not eigenvectors: {vectors}",
    "wrong_eigenvalue_label": "Eigenvector associated with the wrong eigenvalue: {items}",
    "missing_eigenvectors": "Missing eigenvectors spanning the eigenspace of: {values}",
    "not_eigenspace": "Some of the subspaces given is not an eigenspace.",
    "wrong_eigenspace_label": "Eigenspace associated with the wrong eigenvalue.",
    "missing_eigenspaces": "Missing the eigenspaces of: {values}",
    "no_vectors_found": "no vectors found",
    "no_subspaces_found": "no subspaces found",
    "contains_strings": "it contains text strings",
    "unrecognised_item": "element not recognised: {x}",
    "different_sizes": "vectors of different sizes",
    "not_a_generalized_inverse": "G does not satisfy A·G·A = A.",
    "wrong_size": "The size should be {expected}.",
    "not_a_solution": "It is not a solution of the system.",
    "column_given": "a row or column matrix was given instead of a vector",
    "not_close": "The value is not correct.",
    "not_invertible": "The matrix is not invertible.",
    "wrong_vector": "It is not the right vector.",
    "not_orthogonal": "The vectors are not orthogonal to each other.",
    "not_unit": "The vectors are not unit vectors.",
    "exact_value_asked": "An exact value was asked, not a decimal approximation.",
    "decimal_value": "decimal value instead of an exact one",
}


def msg(msg_id, **kw):
    """The message msg_id in the exam's language, with {placeholders} filled in."""
    text = MESSAGES.get(msg_id, msg_id)
    try:
        return text.format(**kw)
    except (KeyError, IndexError, ValueError):
        return text


class Format(Exception):
    """The answer is in a format the check doesn't recognise: FORMAT flag, score 0 until reviewed."""


class Latex(str):
    """A string that is already LaTeX (to_latex returns it unchanged)."""


class Out(object):
    """What one check reports besides its score."""

    def __init__(self):
        self.notes = []      # for the student, shown in the report
        self.flags = []      # for the reviewer only: [{"code": ..., "message": ...}]
        self.key = None      # what to show as the solution (object or Latex); default: the check's key
        self.own = None      # score that is correct only with the student's own earlier answers (carry-forward)
        self.own_key = None  # the key computed from the student's own data, when relevant
        self.shown = _UNSET  # what to show as the student's answer, if not the variable's value

    def note(self, text):
        if text:
            self.notes.append(str(text))

    def flag(self, code, message=""):
        self.flags.append({"code": str(code), "message": str(message)})


class _Unset(object):
    def __repr__(self):
        return "<unset>"


_UNSET = _Unset()


class Check(object):
    def __init__(self, part, sub, var, fn=None, key=None, manual=False, params_dependent=False, label=None):
        if fn is None and not manual:
            raise ValueError("check %s.%s: give fn, or manual=True" % (part, sub))
        self.part, self.sub, self.var, self.fn, self.key = str(part), str(sub), var, fn, key
        self.manual, self.params_dependent, self.label = manual, params_dependent, label

    @property
    def id(self):
        return "%s.%s" % (self.part, self.sub)


def check(part, sub, var, fn=None, key=None, manual=False, params_dependent=False, label=None):
    """One subpart: the answer variable ``var`` is checked by ``fn(value, keys, ctx, out) -> score``.

    key: the solution to show (an object, a Latex string, or a function of the keys).
    manual: no automatic check; the answer and key are recorded for the reviewer.
    params_dependent: the right answer depends on params(); re-checked with the params of the ID typed in the
    notebook when it differs from the file's (PARAMS_MISMATCH).
    """
    return Check(part, sub, var, fn, key, manual, params_dependent, label)


# ---------------------------------------------------------------- text helpers
def trunc(s, n=MAXLEN):
    s = str(s)
    return s if len(s) <= n else s[:n] + " ... [truncated]"


def safe_repr(x):
    try:
        return trunc(repr(x))
    except Exception as e:  # noqa: BLE001 -- student objects can fail in any way
        return "<repr failed: %s>" % type(e).__name__


def short(x, n=60):
    s = safe_repr(x).replace("\n", " ")
    return s if len(s) <= n else s[:n] + "..."


def is_blank(v):
    if v is None:
        return True
    if isinstance(v, str) and v.strip() == "":
        return True
    if isinstance(v, (list, tuple, set, frozenset, dict)) and len(v) == 0:
        return True
    return False


# ---------------------------------------------------------------- LaTeX
_LATEX_HOOKS = []


def register_latex(fn):
    """fn(x) -> LaTeX string, or None to pass. Libraries register theirs (e.g. Sage's latex)."""
    _LATEX_HOOKS.append(fn)


def _tex_text(s):
    rep = {"\\": r"\backslash ", "{": r"\{", "}": r"\}", "_": r"\_", "#": r"\#", "%": r"\%", "&": r"\&",
           "$": r"\$", "^": r"\hat{}", "~": r"\sim "}
    return r"\text{%s}" % "".join(rep.get(ch, ch) for ch in s)


def _default_latex(x, depth=0):
    if depth > 6:
        return _tex_text(short(x))
    if isinstance(x, Latex):
        return str(x)
    if isinstance(x, bool):
        return r"\mathrm{%s}" % x
    if isinstance(x, str):
        return _tex_text(x)
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        return "%.6g" % x
    if isinstance(x, complex):
        return "%.6g%+.6gi" % (x.real, x.imag)
    if hasattr(x, "tolist") and hasattr(x, "shape"):  # numpy arrays and scalars
        try:
            t = x.tolist()
            if getattr(x, "ndim", 0) == 2:
                rows = [" & ".join(_default_latex(e, depth + 1) for e in r) for r in t]
                return r"\begin{pmatrix}%s\end{pmatrix}" % r" \\ ".join(rows)
            return _default_latex(t, depth + 1)
        except Exception:  # noqa: BLE001
            pass
    if isinstance(x, (list, tuple, set, frozenset)):
        items = list(x)
        if isinstance(x, (set, frozenset)):
            try:
                items = sorted(items)
            except TypeError:
                pass
        inner = ", ".join(_default_latex(e, depth + 1) for e in items)
        if isinstance(x, (set, frozenset)):
            return r"\{%s\}" % inner
        return (r"\left[%s\right]" if isinstance(x, list) else r"\left(%s\right)") % inner
    if isinstance(x, dict):
        return r"\{%s\}" % ", ".join("%s: %s" % (_default_latex(k, depth + 1), _default_latex(v, depth + 1))
                                     for k, v in x.items())
    try:
        import numbers
        if isinstance(x, numbers.Number):
            return str(x)
    except Exception:  # noqa: BLE001
        pass
    return _tex_text(short(x, 300))


def to_latex(x):
    if isinstance(x, Latex):
        return str(x)
    if isinstance(x, _Example):
        return trunc(msg("for_example") + (to_latex(x.x) or ""))
    for hook in reversed(_LATEX_HOOKS):
        try:
            r = hook(x)
        except Exception:  # noqa: BLE001
            r = None
        if r is not None:
            return trunc(r)
    try:
        return trunc(_default_latex(x))
    except Exception:  # noqa: BLE001
        return None


class _Example(object):
    """A key shown as an example. Rendered lazily: keys are often built when the grader is loaded, before the
    exam's language is set, and the prefix must be in that language."""
    __slots__ = ("x",)

    def __init__(self, x):
        self.x = x


def example(x):
    """Key shown as an example of a correct answer, for non-unique answers (a basis, an eigenvector...)."""
    return _Example(x)


# ---------------------------------------------------------------- running the checks
def _key_latex(c, keys):
    k = c.key
    if k is None:
        return None
    try:
        if isinstance(k, (_types.FunctionType, _types.MethodType)):  # not just callable: Sage polynomials are
            k = k(keys)
        return None if k is None else to_latex(k)
    except Exception:  # noqa: BLE001
        return None


def _score(s):
    s = float(s)
    if s != s:  # NaN
        return 0.0
    return min(max(s, 0.0), 1.0)


def run_checks(grader, ns, params, notebook_id=None, rerun=False):
    """Run every check with these params: {(part, sub): record}.

    ctx also tells checks the ID typed in the notebook (notebook_id) and whether this is the second run, with
    the typed ID's params (rerun), after an ID mismatch."""
    keys_fn = grader.get("keys")
    keys = keys_fn(params) if keys_fn else params
    ctx = {"ns": ns, "params": params, "keys": keys, "score": {}, "notebook_id": notebook_id, "rerun": rerun}
    recs = {}
    for c in grader["CHECKS"]:
        out = Out()
        rec = {"key_latex": _key_latex(c, keys)}
        if c.label:
            rec["label"] = c.label
        if c.var not in ns:
            rec.update(status="manual" if c.manual else "undefined", score=0.0)
        else:
            val = ns[c.var]
            if is_blank(val):
                rec.update(status="manual" if c.manual else "blank", score=0.0)
                if c.manual:
                    rec["blank"] = True
            elif c.manual:
                rec.update(status="manual", score=0.0, student_latex=to_latex(val), student_repr=safe_repr(val))
            else:
                try:
                    s = c.fn(val, keys, ctx, out)
                except Format as e:
                    s = 0
                    out.flag("FORMAT", str(e))
                except Exception as e:  # noqa: BLE001 -- a check must never stop the others
                    s = 0
                    out.flag("ERROR", "%s: %s" % (type(e).__name__, trunc(e, 300)))
                shown = val if out.shown is _UNSET else out.shown
                rec.update(status="evaluated", score=_score(s or 0), student_latex=to_latex(shown),
                           student_repr=safe_repr(shown))
                if out.own is not None:
                    rec["own_score"] = _score(out.own)
                if out.key is not None:
                    rec["key_latex"] = to_latex(out.key)
                if out.own_key is not None:
                    rec["own_key_latex"] = to_latex(out.own_key)
        ctx["score"][(c.part, c.sub)] = rec["score"]
        rec["notes"], rec["flags"] = out.notes, out.flags
        recs[(c.part, c.sub)] = rec
    return recs


def _id_str(x):
    return str(x).strip().strip("'\"")


def _jsonable(o):
    try:
        i = int(o)
        if i == o:
            return i
    except Exception:  # noqa: BLE001
        pass
    try:
        return float(o)
    except Exception:  # noqa: BLE001
        return str(o)


def cellmark_main(ns, student_id, settings, grader):
    """Grade the namespace ``ns`` of one submission: returns the payload (a JSON-able dict)."""
    settings = settings or {}
    MESSAGES.update(settings.get("messages") or {})
    student_id = str(student_id)
    flags = []
    params_fn = grader.get("params")
    params = params_fn(student_id) if params_fn else {}
    id_var = settings.get("id_var", "STUDENT_ID")
    nb_id = ns.get(id_var, None)
    typed = None if is_blank(nb_id) else _id_str(nb_id)
    recs = run_checks(grader, ns, params, notebook_id=typed)
    nb_params = None
    if is_blank(nb_id) or _id_str(nb_id) == "":
        flags.append({"code": "ID_EMPTY", "message": "%s is empty in the notebook" % id_var})
    elif _id_str(nb_id) != student_id:
        s = _id_str(nb_id)
        flags.append({"code": "ID_MISMATCH", "message": "%s in the notebook (%s) != file ID (%s)"
                      % (id_var, s, student_id)})
        if params_fn:
            try:
                p2 = params_fn(s)
            except Exception:  # noqa: BLE001
                p2 = None
            if p2 is not None and p2 != params:
                nb_params = p2
                recs2 = run_checks(grader, ns, p2, notebook_id=typed, rerun=True)
                for c in grader["CHECKS"]:
                    if not c.params_dependent:
                        continue
                    k = (c.part, c.sub)
                    r, r2 = recs[k], recs2[k]
                    if r["status"] == "evaluated" and r["score"] < 1 and r2.get("score", 0) > r["score"]:
                        r["own_score"] = max(r.get("own_score", 0), r2["score"])
                        r["own_key_latex"] = r2.get("key_latex")
                        r["flags"].append({"code": "PARAMS_MISMATCH", "message":
                                           "correct with the parameters of the ID typed in the notebook (%s)" % s})

    parts = {}
    for (part, sub), rec in recs.items():
        parts.setdefault(part, {"subparts": {}})["subparts"][sub] = rec
    names = {}
    for var in settings.get("name_vars", []):
        v = ns.get(var, None)
        names[var] = "" if v is None else str(v)
    payload = {
        "cellmark": PAYLOAD_VERSION, "student_id": student_id, "params": params,
        "notebook_id": None if nb_id is None else _id_str(nb_id), "notebook_params": nb_params,
        "names": names, "parts": parts, "flags": flags,
    }
    return _json.loads(_json.dumps(payload, default=_jsonable))


def summary_text(payload):
    lines = []
    for part, p in payload["parts"].items():
        items = []
        for sub, r in p["subparts"].items():
            v = ("%.2f" % r["score"]) if r["status"] == "evaluated" else r["status"]
            items.append("%s=%s%s" % (sub, v, "!" if r["flags"] else ""))
        lines.append("%s: %s" % (part, " ".join(items)))
    for f in payload["flags"]:
        lines.append("! %s: %s" % (f["code"], f["message"]))
    return "\n".join(lines)


def emit(payload):
    """Display the payload as the cell's output, where cellmark collects it."""
    text = summary_text(payload)
    try:
        from IPython.display import display
    except ImportError:
        print(_json.dumps(payload))
        return
    display({MIME: payload, "text/plain": text}, raw=True)
