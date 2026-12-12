"""End to end on examples/python-numpy with the python3 kernel (needs ipykernel and numpy in it)."""
import csv
import os

import pytest

from cellmark.cli import main

pytestmark = pytest.mark.kernel


def test_example_passes_cellmark_test(numpy_example, monkeypatch):
    monkeypatch.chdir(numpy_example)
    assert main(["test"]) == 0


def test_all_on_test_submissions(numpy_example, monkeypatch):
    monkeypatch.chdir(numpy_example)
    assert main(["all", "--dir", "tests/submissions"]) == 0
    with open(os.path.join(numpy_example, "output", "grades.csv")) as f:
        grades = {r["id"]: float(r["grade"]) for r in csv.DictReader(f)}
    assert set(grades) == {"100013", "100024", "100035", "100046", "100057"}  # no_id.ipynb skipped
    assert grades["100024"] == 2.0 and grades["100013"] == 9.0  # 1d (manual) is pending: 9 of 10


def _sage_kernel():
    """A Jupyter kernel for Sage: $CELLMARK_KERNEL, or the first kernelspec whose language is sage."""
    if os.environ.get("CELLMARK_KERNEL"):
        return os.environ["CELLMARK_KERNEL"]
    try:
        from jupyter_client.kernelspec import KernelSpecManager
        specs = KernelSpecManager().get_all_specs()
    except Exception:  # noqa: BLE001
        return None
    return next((name for name, s in specs.items() if s["spec"].get("language") == "sage"), None)


@pytest.mark.sage
@pytest.mark.parametrize("example", ["linear-algebra-sage", "orthogonality-sage"])
def test_sage_example_passes_cellmark_test(example, tmp_path, monkeypatch):
    import shutil

    from .conftest import EXAMPLES
    kernel = _sage_kernel()
    if not kernel:
        pytest.skip("no Sage Jupyter kernel")
    dst = tmp_path / example
    shutil.copytree(os.path.join(EXAMPLES, example), dst, ignore=shutil.ignore_patterns("work", "output"))
    monkeypatch.chdir(dst)
    assert main(["test", "--kernel", kernel]) == 0


def test_python_template_passes_cellmark_test(tmp_path, monkeypatch):
    import shutil

    from .conftest import ROOT
    dst = tmp_path / "my-exam"
    shutil.copytree(os.path.join(ROOT, "src", "cellmark", "templates", "python"), dst)
    monkeypatch.chdir(dst)
    assert main(["test"]) == 0
