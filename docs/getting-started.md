# Getting started

## Install

cellmark needs Python 3.10 or later, and a Jupyter kernel for your exams' language.

```sh
pip install "git+https://github.com/GeraGC/cellmark"      # or, from a clone: pip install -e .
cellmark --version
```

It runs submissions with Jupyter kernels that are already installed. It doesn't install them:

- **Python exams**: the standard `python3` kernel, with whatever the exam imports (numpy...) installed in it.
- **SageMath exams**: a Sage installation provides a kernel, usually called `sagemath`. Run
  `jupyter kernelspec list` to see what yours is called. If the name differs from the exam's config, use
  `--kernel NAME` or `export CELLMARK_KERNEL=NAME` rather than editing the config: the config stays valid
  for colleagues whose kernel has the standard name.

## Try an example

The repository has three complete exams with graders and fictional students: `python-numpy`,
`linear-algebra-sage` and `orthogonality-sage` (whose grader an LLM agent wrote from these docs):

```sh
cd examples/python-numpy               # or examples/linear-algebra-sage (needs Sage)
cellmark test                          # grade the solutions, the blank exam and 5 test students; compare
cellmark try tests/submissions/100024.ipynb      # what the grader saw in one notebook
cellmark all --dir tests/submissions   # grade a folder of <id>.ipynb files -> site/ and output/
cellmark serve --open                  # the site, with the grading mode saving as you go
```

Open `site/index.html` for the overview, a student's page for their answers and code, and `grade.html` for the
grading mode ([reviewing.md](reviewing.md)).

## Your own exam

### 1. Start the exam folder

From your exam notebook (recommended):

```sh
cellmark init ~/exams/midterm --notebook exam.ipynb --solutions exam_solutions.ipynb
```

`init` reads the notebook and detects:

- exercises and parts, from headings in English, Catalan, Spanish, French, German, Italian or Portuguese, or from
  `section:1a` cell tags;
- the answer variables of each part (`e1a_rank`, `exercise_1_a`...);
- the student ID and name variables, and the ID format, from the solutions;
- the kernel and the check libraries.

It then asks for the rest: title, language, points per part, intake mode, carry-forward. `--yes` takes the
defaults without asking. It writes `config.json`, a `grader.py` with one stub per subpart, `tests/` and a
`.gitignore`. The stubs are manual checks: until you write them, those subparts go to the grading mode.

If your notebook doesn't follow the conventions yet, see [exam-authoring.md](exam-authoring.md), or start from a
template:

```sh
cellmark init ~/exams/midterm --template sage      # or python
```

### 2. Points

Edit `parts` in `config.json` ([configuration.md](configuration.md)), or open the config editor:
`cellmark report` then `cellmark serve`, and click *Configuration*.

### 3. The grader

Write one check per subpart in `grader.py` ([grader-cell.md](grader-cell.md), [checks-reference.md](checks-reference.md)).
An LLM can do most of this well if you give it [llm/GRADER_AUTHORING.md](llm/GRADER_AUTHORING.md). Ready-made
prompts are in [llm/prompts.md](llm/prompts.md).

### 4. Test it

Write a few fictional students that exercise the grader, list what each must get in `tests/expected.json`, and
run `cellmark test` until everything passes ([testing-a-grader.md](testing-a-grader.md)).

### 5. Grade

Put the submissions in `input/submissions/` (as files named after the ID, or a Moodle download, see
[lms-moodle.md](lms-moodle.md)), then:

```sh
cellmark all              # intake -> prepare -> run -> collect -> report
cellmark serve --open     # review what needs a human
cellmark report           # after changing points or the review
```

Upload `output/grades.csv` and `output/feedback.zip` to your platform. Before sharing anything, read
[privacy.md](privacy.md).

## Commands

| Command | Does |
|---|---|
| `cellmark init DIR` | Start an exam folder (`--notebook`, `--solutions`, `--template`, `--yes`). |
| `cellmark all` | intake → prepare → run → collect → report. `--dir` skips intake; `--only ID,ID` limits the run. |
| `cellmark test` | Grade solutions, blank template and test submissions; compare with `tests/expected.json`. |
| `cellmark try NB` | Grade one notebook and print what the grader saw. |
| `cellmark report` | Recompute marks (points, review) and rebuild `site/` and `output/`. |
| `cellmark serve` | Serve the site; the grading mode and the config editor save directly. |
| `cellmark import-review FILE...` | Merge review files exported from the grading mode. |
| `cellmark intake`, `prepare`, `run`, `collect` | The individual steps. |

Every command works in the exam folder, or with `--config PATH`. `--kernel` or `$CELLMARK_KERNEL` override the
config's kernel, and `--out DIR` puts generated files elsewhere. Notebooks are prepared and run again only when
something that affects them changed (the submission, the grader, the libraries, the kernel); `--force` re-runs
everything.
