import json
from importlib import resources

import pytest

from cellmark import graderlib
from cellmark.graderlib import runtime
from cellmark.graderlib.runtime import Format, Latex, check, to_latex

GRADER = '''
def params(sid):
    return {"d": int(sid[-1])}

def keys(p):
    return {"double": 2 * p["d"]}

def chk_double(v, k, ctx, out):
    return check_int(v, k["double"], out)

def chk_fmt(v, k, ctx, out):
    raise Format("not readable")

def chk_boom(v, k, ctx, out):
    return 1 / 0

def chk_own(v, k, ctx, out):
    out.own = 1
    out.flag("CONSISTENCY", "own data")
    out.key = Latex("x")
    return 0.25

CHECKS = [
    check("1a", "double", "a", chk_double, key=lambda k: k["double"], params_dependent=True),
    check("1a", "fmt", "b", chk_fmt),
    check("1b", "boom", "c", chk_boom),
    check("1b", "own", "d", chk_own),
    check("1c", "blank", "e", chk_double),
    check("1c", "undef", "zzz", chk_double),
    check("2a", "manual", "f", manual=True, key="hand"),
]
'''


def run(ns, sid="12", settings=None):
    g = graderlib.exec_grader([], "grader.py", GRADER)
    settings = settings or {"id_var": "ID", "name_vars": ["NAME"]}
    return g["cellmark_main"](ns, sid, settings, g)


def sub(p, key):
    part, s = key.split(".")
    return p["parts"][part]["subparts"][s]


def test_statuses_and_flags():
    p = run({"ID": "12", "NAME": "Ann", "a": 4, "b": 1, "c": 1, "d": 1, "e": "", "f": "my text"})
    assert p["flags"] == [] and p["names"] == {"NAME": "Ann"}
    assert sub(p, "1a.double")["score"] == 1 and sub(p, "1a.double")["key_latex"] == "4"
    assert sub(p, "1a.fmt")["flags"][0]["code"] == "FORMAT"
    assert sub(p, "1b.boom")["flags"][0]["code"] == "ERROR" and "ZeroDivisionError" in sub(p, "1b.boom")["flags"][0][
        "message"]
    own = sub(p, "1b.own")
    assert own["score"] == 0.25 and own["own_score"] == 1 and own["key_latex"] == "x"
    assert sub(p, "1c.blank")["status"] == "blank" and sub(p, "1c.undef")["status"] == "undefined"
    m = sub(p, "2a.manual")
    assert m["status"] == "manual" and m["student_repr"] == "'my text'" and m["key_latex"] == r"\text{hand}"


def test_payload_matches_schema():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(resources.files("cellmark").joinpath("schema/grader-payload.schema.json").read_text())
    jsonschema.validate(run({"ID": "", "a": 4}), schema)


def test_id_checks_and_params_mismatch():
    p = run({"ID": ""})
    assert [f["code"] for f in p["flags"]] == ["ID_EMPTY"]
    # file 12 (d=2, key 4); the notebook says 13 (d=3, key 6) and the answer is 6
    p = run({"ID": "13", "a": 6})
    assert [f["code"] for f in p["flags"]] == ["ID_MISMATCH"]
    r = sub(p, "1a.double")
    assert r["score"] == 0 and r["own_score"] == 1 and r["own_key_latex"] == "6"
    assert [f["code"] for f in r["flags"]] == ["PARAMS_MISMATCH"]
    assert p["notebook_params"] == {"d": 3}


def test_messages_are_localised():
    p = run({"ID": "12", "a": 5}, settings={"messages": {"expected_value": "Valor: {key}"}})
    assert sub(p, "1a.double")["notes"] == ["Valor: 4"]
    runtime.MESSAGES["expected_value"] = "The expected value is {key}."  # restore for other tests


def test_example_key_is_localised_at_run_time():
    # keys built when the grader is loaded, before the exam's language is set
    src = GRADER + '\nCHECKS.append(check("3a", "eg", "g", chk_double, key=example([1, 2])))\n'
    g = graderlib.exec_grader([], "grader.py", src)
    try:
        p = g["cellmark_main"]({"ID": "12"}, "12", {"id_var": "ID", "messages": {"for_example": r"\text{p. ex. }"}}, g)
        assert sub(p, "3a.eg")["key_latex"] == r"\text{p. ex. }\left[1, 2\right]"
    finally:
        runtime.MESSAGES["for_example"] = r"\text{e.g. }"  # restore for other tests


def test_check_needs_fn_or_manual():
    with pytest.raises(ValueError):
        check("1a", "x", "x")


def test_default_latex():
    assert to_latex([True, 1, "a_b"]) == r"\left[\mathrm{True}, 1, \text{a\_b}\right]"
    assert to_latex({2, 1}) == r"\{1, 2\}"
    assert to_latex(Latex(r"\alpha")) == r"\alpha"
    np = pytest.importorskip("numpy")
    assert to_latex(np.array([[1, 2], [3, 4]])) == r"\begin{pmatrix}1 & 2 \\ 3 & 4\end{pmatrix}"


def test_format_is_exception():
    assert issubclass(Format, Exception)


def test_cell_source_compiles():
    src = graderlib.grader_cell_source(["numpy"], "grader.py", GRADER, "12", {"id_var": "ID"})
    compile(src, "cell", "exec")
    assert "checks_numpy.py" in src and "__cellmark_injected__" in src
