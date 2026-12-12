"""Generic checks in plain Python: integers, booleans, numbers, words, sets. Always injected.

Every check takes the student's value and ``out`` (see runtime.Out), returns a score in [0, 1], and raises
``Format`` when it can't read the answer. ``wrong_note`` customises the note given for a wrong answer
(None: the default note; "": no note).
"""
if "__cellmark_injected__" not in globals():  # importable outside a kernel too (tests, editors)
    from cellmark.graderlib.runtime import *  # noqa: F403

import math as _math
import numbers as _numbers

TRUE_WORDS = ("true", "t", "yes", "y", "1", "si", "sí", "s", "cert", "certa", "v", "oui", "ja", "vrai")
FALSE_WORDS = ("false", "f", "no", "n", "0", "fals", "falsa", "non", "nein", "faux")


def _note(out, wrong_note, default):
    out.note(default if wrong_note is None else wrong_note)


def _is_number_like(x):
    if isinstance(x, (bool, str, list, tuple, dict, set, frozenset)):
        return False
    if isinstance(x, _numbers.Number):
        return True
    return hasattr(x, "__index__") or hasattr(x, "__float__")


# ---------------------------------------------------------------- numbers
def as_int(x):
    """An integer from an int, an integral float/rational, a numeric string, numpy or Sage integers."""
    if isinstance(x, bool):
        raise Format(msg("not_an_integer", x=short(x)))
    if isinstance(x, str):
        s = x.strip().strip("'\"")
        try:
            return int(s)
        except ValueError:
            try:
                f = float(s)
            except ValueError:
                raise Format(msg("not_an_integer", x=short(x)))
            x = f
    if hasattr(x, "__index__") and not hasattr(x, "shape"):
        try:
            return int(x.__index__())
        except Exception:  # noqa: BLE001
            pass
    try:
        i = int(x)
        if i == x:
            return i
    except Exception:  # noqa: BLE001
        pass
    raise Format(msg("not_an_integer", x=short(x)))


def check_int(x, key, out, wrong_note=None):
    if as_int(x) == int(key):
        return 1
    _note(out, wrong_note, msg("expected_value", key=key))
    return 0


def as_float(x):
    if isinstance(x, bool):
        raise Format(msg("not_a_number", x=short(x)))
    if isinstance(x, str):
        try:
            return float(x.strip().strip("'\"").replace(",", "."))
        except ValueError:
            raise Format(msg("not_a_number", x=short(x)))
    try:
        return float(x)
    except Exception:  # noqa: BLE001
        raise Format(msg("not_a_number", x=short(x)))


def close(a, b, rel_tol=1e-6, abs_tol=1e-9):
    return _math.isclose(float(a), float(b), rel_tol=rel_tol, abs_tol=abs_tol)


def check_number(x, key, out, rel_tol=1e-6, abs_tol=1e-9, wrong_note=None):
    """A real number compared with a tolerance (never compare floats exactly)."""
    if close(as_float(x), key, rel_tol, abs_tol):
        return 1
    _note(out, wrong_note, msg("not_close"))
    return 0


# ---------------------------------------------------------------- booleans
def as_bool(x):
    """True/False from bools, 0/1, words in several languages, numpy bools, Sage relations."""
    if isinstance(x, bool):
        return x
    if isinstance(x, str):
        s = x.strip().strip("'\"").lower()
        if s in TRUE_WORDS:
            return True
        if s in FALSE_WORDS:
            return False
        raise Format(msg("not_a_bool", x=short(x)))
    t = type(x)
    if t.__name__ in ("bool_", "bool8", "BooleanType") or (t.__module__ == "numpy" and t.__name__ == "bool"):
        return bool(x)
    try:
        if hasattr(x, "is_relational") and x.is_relational():
            return bool(x)
    except Exception:  # noqa: BLE001
        pass
    if _is_number_like(x):
        try:
            if x == 0:
                return False
            if x == 1:
                return True
        except Exception:  # noqa: BLE001
            pass
    raise Format(msg("not_a_bool", x=short(x)))


def bool_items(x, out):
    """A list of True/False/None (None: not recognised) from a list, tuple, dict (values), vector or string."""
    if isinstance(x, dict):
        out.flag("FORMAT_ALT", msg("dict_values_used"))
        x = list(x.values())
    if isinstance(x, str):
        x = [w for w in x.replace(",", " ").replace("[", " ").replace("]", " ").split() if w]
    if not isinstance(x, (list, tuple)):
        try:
            if hasattr(x, "__len__") and hasattr(x, "__getitem__"):
                x = list(x)
        except Exception:  # noqa: BLE001
            pass
    if not isinstance(x, (list, tuple)):
        raise Format(msg("not_a_list", x=short(x)))
    res = []
    for e in x:
        try:
            res.append(as_bool(e))
        except Format:
            res.append(None)
    return res


def check_bool_list(x, key, out, labels=None):
    """List of booleans, partial credit: fraction of right items. Wrong length or unreadable items: FORMAT."""
    items = bool_items(x, out)
    key = [bool(k) for k in key]
    n = len(key)
    if len(items) != n:
        out.flag("FORMAT", msg("list_length", n=len(items), expected=n))
    if any(i is None for i in items):
        out.flag("FORMAT", msg("list_items_unrecognised"))
    labels = labels or [str(i + 1) for i in range(n)]
    wrong = [i for i in range(n) if i >= len(items) or items[i] != key[i]]
    if wrong:
        out.note(msg("wrong_items", items=", ".join(labels[i] for i in wrong)))
    return float(n - len(wrong)) / n


def check_bool_at(x, i, key, out, n=None):
    """Item i of a list of booleans (when each item is a subpart of its own)."""
    items = bool_items(x, out)
    if n is not None and len(items) != n:
        out.flag("FORMAT", msg("list_length", n=len(items), expected=n))
    if i >= len(items):
        out.note(msg("missing_item", i=i + 1))
        return 0
    out.shown = items[i] if items[i] is not None else list(x)[i]
    if items[i] is None:
        raise Format(msg("not_a_bool", x=short(list(x)[i])))
    return 1 if items[i] == bool(key) else 0


# ---------------------------------------------------------------- words and choices
def normalize_word(w):
    return " ".join(str(w).strip().strip("'\"").lower().split())


def as_choice(x, aliases):
    """The canonical option for x. aliases: {canonical: [accepted spellings]} (the canonical name is accepted)."""
    s = normalize_word(x)
    for canon, words in aliases.items():
        if s == normalize_word(canon) or s in [normalize_word(w) for w in words]:
            return canon
    raise Format(msg("unknown_word", x=short(x)))


def check_choice(x, key, out, aliases, wrong_note=None):
    if as_choice(x, aliases) == key:
        return 1
    _note(out, wrong_note, msg("expected_value", key=key))
    return 0


def check_word_list(x, key, out, aliases, labels=None):
    """List of options (e.g. "Consistent"/"Inconsistent"), partial credit per item."""
    if isinstance(x, str):
        x = [w for w in x.replace(",", " ").replace("[", " ").replace("]", " ").split() if w]
    if not isinstance(x, (list, tuple)):
        raise Format(msg("not_a_list", x=short(x)))
    n = len(key)
    if len(x) != n:
        out.flag("FORMAT", msg("list_length", n=len(x), expected=n))
    got = []
    for e in x:
        try:
            got.append(as_choice(e, aliases))
        except Format:
            got.append(None)
    if any(g is None for g in got):
        out.flag("FORMAT", msg("unknown_word", x=short([e for e, g in zip(x, got) if g is None])))
    labels = labels or [str(i + 1) for i in range(n)]
    wrong = [i for i in range(n) if i >= len(got) or got[i] != key[i]]
    if wrong:
        out.note(msg("wrong_items", items=", ".join(labels[i] for i in wrong)))
    return float(n - len(wrong)) / n


# ---------------------------------------------------------------- sets of numbers
def as_number_set(x, convert=as_float):
    """A set of numbers from a number, a list/tuple/set, a dict (its values), or ``x == 2`` relations."""
    items = list(x) if isinstance(x, (list, tuple, set, frozenset)) else [x]
    out = set()
    while items:
        it = items.pop()
        if isinstance(it, dict):
            items.extend(it.values())
            continue
        if isinstance(it, (list, tuple, set, frozenset)):
            items.extend(it)
            continue
        if hasattr(it, "is_relational"):
            try:
                if it.is_relational():
                    it = it.rhs()
            except Exception:  # noqa: BLE001
                pass
        out.add(convert(it))
    return out


def check_number_set(x, key, out, convert=as_float, wrong_note=None):
    """Same set of values (order and repetitions ignored)."""
    if as_number_set(x, convert) == set(convert(k) for k in key):
        return 1
    _note(out, wrong_note, msg("expected_value", key=sorted(key)))
    return 0
