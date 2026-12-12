import json

import pytest

from cellmark.config import ConfigError, Paths, load_config

from .conftest import write_config


def test_defaults_and_weights(tmp_path):
    cfg = load_config(write_config(tmp_path))
    assert cfg["exam_id"] == tmp_path.name
    assert cfg["kernel"]["name"] == "python3" and cfg.grader_libs == []
    subs = cfg.subparts("1a")
    assert [(s.key, s.points) for s in subs] == [("1a.x", 0.5), ("1a.y", 1.5)]
    (m,) = cfg.subparts("1b")
    assert m.manual and m.key == "1b._" and m.points == 1
    assert cfg.max_total == 3 and cfg.pass_mark == 1.5


def test_sage_kernel_defaults_to_sage_lib(tmp_path):
    cfg = load_config(write_config(tmp_path, kernel={"name": "sagemath", "language": "sage"}))
    assert cfg.grader_libs == ["sage"]


@pytest.mark.parametrize("over, fragment", [
    ({"parts": {}}, "non-empty"),
    ({"parts": {"1a": {}}}, "points"),
    ({"parts": {"1a": {"points": 1, "subparts": {"a.b": "x"}}}}, "must not contain"),
    ({"intake": {"filename_pattern": "^(.*)$"}}, "(?P<id>"),
    ({"structure": {"part_pattern": "("}}, "invalid regular expression"),
    ({"marking": {"carry_forward_fraction": 2}}, "carry_forward_fraction"),
    ({"grader": {"libs": ["r"]}}, "unknown library"),
])
def test_validation(tmp_path, over, fragment):
    with pytest.raises(ConfigError) as e:
        load_config(write_config(tmp_path, **over))
    assert fragment in str(e.value)


def test_find_config_upwards(tmp_path, monkeypatch):
    write_config(tmp_path)
    sub = tmp_path / "a" / "b"
    sub.mkdir(parents=True)
    monkeypatch.chdir(sub)
    assert load_config().root == str(tmp_path)


def test_paths_out(tmp_path):
    cfg = load_config(write_config(tmp_path))
    p = Paths(cfg, out=str(tmp_path / "o"))
    assert p.results == str(tmp_path / "o" / "work" / "results")
    assert p.submissions_raw == str(tmp_path / "input" / "submissions")  # inputs stay in the exam folder


def test_example_configs_match_schema():
    jsonschema = pytest.importorskip("jsonschema")
    from importlib import resources
    schema = json.loads(resources.files("cellmark").joinpath("schema/config.schema.json").read_text())
    import os

    from .conftest import EXAMPLES
    for ex in os.listdir(EXAMPLES):
        path = os.path.join(EXAMPLES, ex, "config.json")
        if os.path.exists(path):
            with open(path) as f:
                jsonschema.validate(json.load(f), schema)
