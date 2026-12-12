# Configuration

Each exam folder has a `config.json`. Only `parts` is required; every other key has a default. Paths are
relative to the folder holding `config.json`.

You don't have to edit the JSON by hand:

- **`cellmark init`** writes it from your exam notebook, asking what it can't detect ([getting-started.md](getting-started.md)).
- **`config.html`**, in the generated site, is a form for every key. It shows defaults in grey, edits parts and
  subparts with live point totals, and keeps any key it doesn't know. Under `cellmark serve` it checks the
  config and saves it, keeping the previous version as `config.json.bak`. Opened from disk, it downloads the
  new `config.json` for you to put in place.
- In an editor that understands JSON Schema (VS Code and others), the line
  `"$schema": ".../cellmark/schema/config.schema.json"` gives completion and checks as you type.

cellmark checks the config on every command and lists all its problems at once.

## Parts and points

```json
"parts": {
  "1a": {"points": 1},
  "1b": {"points": 2, "subparts": {"basis": {"label": "Basis of the kernel", "weight": 3},
                                   "dim": "Dimension of the kernel"}},
  "2a": {"points": 1, "manual": true, "subparts": {"explanation": "Why the rank doesn't depend on Δ"}}
}
```

- A part's `points` are split among its subparts by `weight` (default 1 each). In `1b` above, `basis` is worth
  1.5 and `dim` 0.5.
- A subpart is either a label string, or `{"label", "weight", "manual"}`. Subpart names can't contain `.`. A part
  without `subparts` has a single subpart, `_`.
- `manual: true` on a part or subpart: graded by hand, pending until reviewed.
- The total is the sum of the parts' points. The grader works with fractions, so points can change at any time
  (`cellmark report`, with no re-run).

## All keys

| Key | Default | Meaning |
|---|---|---|
| `exam_id` | the folder name | Identifies the exam in review files: an import from another exam is refused. |
| `title` | `""` | Shown in the site and the reports. |
| `language` | `"en"` | Language of the reports, the site and the library's notes: `en`, `ca` (add one by translating `src/cellmark/i18n/en.json`). |
| `template` | `"exam.ipynb"` | The blank exam notebook. |
| `kernel.name` | `"python3"` | Jupyter kernel to run submissions with (`jupyter kernelspec list`). `--kernel` or `$CELLMARK_KERNEL` override it on one machine. |
| `kernel.display_name`, `kernel.language` | `"Python 3"`, `"python"` | Written into the prepared notebooks. `language: "sage"` makes `sage` the default library. |
| `students.id_var` | `"STUDENT_ID"` | Variable where students type their ID. |
| `students.name_vars` | `{"first_name": "NAME", "last_name": "SURNAME"}` | Variables with the student's name (used when there is no class list). |
| `students.id_pattern` | `^[A-Za-z0-9_.-]+$` | Regular expression every student ID must match. Files whose ID doesn't match are skipped. |
| `intake.mode` | `"plain"` | `plain` (files named after the ID) or `moodle` (a Moodle "download all submissions" folder). See [lms-moodle.md](lms-moodle.md). |
| `intake.filename_pattern` | `^(?P<id>[A-Za-z0-9_.-]+)\.ipynb$` | Plain mode: a regular expression with a named group `id`. |
| `intake.moodle_fullname` | `"{first_name} {last_name}"` | Moodle mode: how Moodle writes full names in file names. |
| `class_list.file` | `null` | Class list (`.csv`, `.ods` or `.xlsx`, first sheet, a header row). Optional in plain mode, needed in Moodle mode. |
| `class_list.columns` | `ID number`, `First name`, `Last name` | The class list's column headers for `id`, `first_name`, `last_name`. |
| `structure.exercise_pattern`, `structure.part_pattern` | English headings | Regular expressions for exercise and part headings (first group: the number or the letter). See [exam-authoring.md](exam-authoring.md). |
| `structure.statement_skip_pattern` | `Answer`/`To answer` | Markdown cells matching it are left out of the statement shown in reports. |
| `structure.answer_prefix` | `"e{part}_"` | How answer variables start: `{part}` (1a), `{ex}` (1), `{letter}` (a). Used by `NO_CODE`. |
| `structure.data_calls` | `vector`, `matrix`, `np.array`... | Calls that count as plain data, not computation, for `NO_CODE`. |
| `grader.file` | `"grader.py"` | The grader. |
| `grader.libs` | `["sage"]` for Sage kernels, `[]` otherwise | Check libraries to inject besides `python`: `numpy`, `sage`. |
| `run.cell_timeout` | `60` | Seconds per cell. A cell that runs longer is interrupted, and the notebook continues. |
| `run.parallel_kernels` | `4` | Notebooks run at the same time. |
| `marking.carry_forward_fraction` | `1.0` | Credit for answers right only with the student's own earlier answers: 1 (full), 0.5, 0 (none). |
| `marking.pass_mark` | half the total | Used by the statistics. |
| `flags` | `{}` | Exam-specific flag codes and their meaning, e.g. `{"CONVENTION": "gave P instead of P⁻¹"}`. |
| `site.jupyter_url` | `null` | A Jupyter server you run, e.g. `http://localhost:8888`: student pages get *Open in Jupyter* links. |
| `site.jupyter_root` | `"."` | The folder that server serves, relative to `config.json`. |
| `site.sagebrush` | `false` | Experimental: *Try in Sagebrush* links that open a student's code, up to a part, in a notebook running in the reviewer's browser ([reviewing.md](reviewing.md#experimental-try-in-sagebrush)). |
| `site.sagebrush_url` | `"https://sagebrush.space/"` | The Sagebrush site those links open. |
| `test.solutions` | `"exam_solutions.ipynb"` | Solved notebook: `cellmark test` expects full marks with no flags. |
| `test.solutions_id` | `null` | ID to grade it as, if its `STUDENT_ID` is empty. |
| `test.blank_id` | `null` | ID to grade the blank template as. Set it, so that the template is tested too. |
| `test.submissions`, `test.expected` | `tests/submissions`, `tests/expected.json` | Test notebooks and what they must get ([testing-a-grader.md](testing-a-grader.md)). |
| `paths.*` | `input/submissions`, `work/...`, `review/review.json`, `site`, `output` | Where things go. `submissions_raw` is relative to the exam folder; the rest are relative to `--out` (default: the exam folder). |

Keys starting with `_` (like `_help`) are ignored. `config.json` may also hold keys cellmark doesn't use; they
are kept.

## Where files go

```text
my-exam/
  config.json  grader.py  exam.ipynb  exam_solutions.ipynb  tests/
  input/submissions/     you put the raw submissions here (never modified)
  work/                  normalised submissions, executed notebooks, results, roster   (generated)
  review/review.json     the review: every reviewer's marks and comments                (keep safe)
  site/                  the teacher's site                                             (generated)
  output/                grades.csv, summary.csv, review.csv, feedback.zip              (generated)
```

Everything but `review/` can be regenerated. `cellmark all --out DIR` puts generated files elsewhere, for
example outside a synced folder. See [privacy.md](privacy.md) for what each folder contains.
