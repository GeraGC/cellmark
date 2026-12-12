# Notes for AI coding agents

## Writing or reviewing an exam grader

Follow [docs/llm/GRADER_AUTHORING.md](docs/llm/GRADER_AUTHORING.md). In short:

- `grader.py` is plain Python (never Sage-preparsed): `**`, `QQ(1)/3`.
- Check non-unique answers by their properties.
- Compute keys from `params()`; mark `params_dependent=True` where they depend on them.
- Never use the student's names for reference data.
- Test with fictional students and `cellmark test`, and hand over a policy table.

Never read or use real student submissions, rosters or review files (`input/`, `work/`, `review/`, `site/`,
`output/`).

## Working on cellmark itself

- Layout: `src/cellmark/` (package), `tests/`, `examples/`, `docs/`. Each module starts with a docstring saying
  what it does.
- Setup: `pip install -e ".[dev]"`.
- Checks: `ruff check .` and `pytest -q`.
  - Tests marked `kernel` need a `python3` Jupyter kernel with numpy.
  - Tests marked `sage` need a Sage kernel and are skipped without one.
  - Tests marked `browser` need Playwright with Chromium.
- `src/cellmark/graderlib/*.py` runs inside student kernels: keep it compatible with Python 3.8, with no
  imports beyond the standard library, numpy (`checks_numpy`) and Sage (`checks_sage`). Every public function
  must appear in `docs/checks-reference.md` (a test checks this).
- `src/cellmark/site/assets/*.js` is plain ES5 with no build step. It must work from `file://`.
  `review.js` is pure logic tested under Node (`tests/test_review_js.py`).
- User-facing strings live in `src/cellmark/i18n/*.json`. Add a key to every language file.
- No real student data anywhere in the repository: examples use fictional students.
