# Changelog

## Unreleased

- **Grading mode**: `n` / `p` and ‹ › buttons go to the next or previous question (or student) that has
  something in the current filter.
- **Fix**: in the grading mode by question, choosing another question in the list did nothing.
- **Fix**: plain intake now looks for an ID among the parts of a file name that `filename_pattern` doesn't match
  (`exam_123456 (1).ipynb`), as documented, before using the ID typed in the notebook.
- **Fix**: keys written as `key=example(...)` showed the English "e.g." in exams in other languages (the prefix
  was fixed when the grader was loaded, before the exam's language was set). It is now added when the key is shown.

## 0.1.0 (first public version)

- **Grading.** Students answer in a plain notebook by assigning answer variables. A grader file (plain Python,
  one `check()` per subpart) is appended to each submission as a cell and run headless in the student's own
  kernel, Python or SageMath. Points live in `config.json` and are applied afterwards.
- **Check libraries** for Python, NumPy and Sage: answers checked by their properties (bases, solutions of
  systems, eigenvectors, orthogonal bases, exact numbers...), many accepted formats, carry-forward credit from a
  student's own earlier answers, per-student data (Δ from the ID), and flags for a human reviewer.
- **`cellmark test` and `cellmark try`**: the solutions must get full marks, the blank template nothing, and
  fictional test students what `tests/expected.json` says.
- **The site**: an overview, one page per student (answers next to keys, highlighted code, the full notebook),
  statistics, and student reports without flags. It works opened from disk, offline: MathJax is bundled.
- **Grading mode** in the browser, replacing spreadsheets: by question or by student, keyboard shortcuts,
  comments, identical answers in one go, undo. Saved by `cellmark serve`, or exported from the browser and
  merged with `cellmark import-review`; conflicts between reviewers are reported, never overwritten.
- **`cellmark init`** reads an exam notebook and writes the config, a grader with one stub per subpart, and the
  tests; or starts from a Sage or Python template. **`config.html`** edits the config in a form.
- **Moodle**: intake of downloaded submissions, class lists (CSV, ODS, XLSX), `grades.csv`, and feedback files
  ready for upload.
- **Documentation**, and a guide for LLM agents writing graders (`docs/llm/`). Three worked examples.
- **Experimental**, off by default: *Try in Sagebrush* links to run a student's code in the browser.
