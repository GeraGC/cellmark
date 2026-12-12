import pytest

from cellmark.graderlib.api_python import (
    Format,
    Out,
    as_bool,
    as_int,
    as_number_set,
    bool_items,
    check_bool_at,
    check_bool_list,
    check_choice,
    check_int,
    check_number,
    check_word_list,
)


def codes(out):
    return [f["code"] for f in out.flags]


@pytest.mark.parametrize("x, v", [(3, 3), ("3", 3), (" '3' ", 3), (3.0, 3), ("3.0", 3)])
def test_as_int(x, v):
    assert as_int(x) == v


@pytest.mark.parametrize("x", [True, "three", 3.5, [3], None])
def test_as_int_rejects(x):
    with pytest.raises(Format):
        as_int(x)


def test_check_int_note():
    out = Out()
    assert check_int(4, 3, out) == 0 and out.notes == ["The expected value is 3."]
    out = Out()
    assert check_int(4, 3, out, wrong_note="") == 0 and out.notes == []


@pytest.mark.parametrize("x, v", [(True, True), ("yes", True), ("Sí", True), (0, False), ("F", False),
                                  (1.0, True)])
def test_as_bool(x, v):
    assert as_bool(x) is v


def test_as_bool_numpy():
    np = pytest.importorskip("numpy")
    assert as_bool(np.True_) is True and as_bool(np.bool_(False)) is False


def test_bool_items_formats():
    out = Out()
    assert bool_items("True, false yes", out) == [True, False, True]
    assert bool_items({"a": True, "b": "no"}, out) == [True, False]
    assert codes(out) == ["FORMAT_ALT"]
    assert bool_items([True, "maybe"], Out()) == [True, None]
    with pytest.raises(Format):
        bool_items(3, Out())


def test_check_bool_list_partial_and_format():
    out = Out()
    assert check_bool_list([True, True, False], [True, False, False], out, labels=["v1", "v2", "v3"]) == \
        pytest.approx(2 / 3)
    assert out.notes == ["Wrong for: v2."]
    out = Out()
    assert check_bool_list([True], [True, False], out) == 0.5
    assert codes(out) == ["FORMAT"]


def test_check_bool_at():
    out = Out()
    assert check_bool_at([True, "no", True], 1, False, out, n=3) == 1
    assert out.shown is False
    out = Out()
    assert check_bool_at([True], 2, True, out) == 0 and out.notes


def test_words():
    aliases = {"Consistent": ["c", "compatible"], "Inconsistent": ["i", "incompatible"]}
    assert check_choice(" compatible ", "Consistent", Out(), aliases) == 1
    out = Out()
    key = ["Consistent", "Consistent", "Inconsistent"]
    assert check_word_list("c, i, x", key, out, aliases) == pytest.approx(1 / 3)
    assert codes(out) == ["FORMAT"]


def test_numbers_and_sets():
    assert check_number("0,1", 0.1, Out()) == 1
    assert check_number(0.1 + 0.2, 0.3, Out()) == 1
    assert as_number_set([1, (2, {"a": 3})]) == {1.0, 2.0, 3.0}
