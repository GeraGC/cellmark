"""Repository hygiene: no package source or doc file may be hidden by .gitignore.

The ignore rules for exam folders (work/, site/, review/, ...) share names with package folders
(src/cellmark/site/, src/cellmark/review/); this guards against the rules swallowing the source.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="not a git checkout")
def test_no_source_file_is_gitignored():
    files = [p for d in ("src", "docs", "tests") for p in (ROOT / d).rglob("*")
             if p.is_file() and "work" not in p.parts
             and not any(part == "__pycache__" or part.endswith(".egg-info") for part in p.parts)]
    rel = [str(p.relative_to(ROOT)) for p in files]
    out = subprocess.run(["git", "check-ignore", "--stdin"], cwd=ROOT, input="\n".join(rel),
                         capture_output=True, text=True)
    ignored = [line for line in out.stdout.splitlines() if line.strip()]
    assert not ignored, f"ignored by .gitignore: {ignored[:10]}"
