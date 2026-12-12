import json
import os
import shutil

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "examples")


@pytest.fixture
def numpy_example(tmp_path):
    """A copy of examples/python-numpy, without generated files."""
    dst = tmp_path / "python-numpy"
    shutil.copytree(os.path.join(EXAMPLES, "python-numpy"), dst, ignore=shutil.ignore_patterns("work", "output"))
    return dst


def write_config(folder, **over):
    cfg = {"parts": {"1a": {"points": 2, "subparts": {"x": "X", "y": {"label": "Y", "weight": 3}}},
                     "1b": {"points": 1, "manual": True}}}
    cfg.update(over)
    path = os.path.join(folder, "config.json")
    with open(path, "w") as f:
        json.dump(cfg, f)
    return path
