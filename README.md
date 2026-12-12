# cellmark

Grading of Jupyter notebook exams (SageMath or Python) for people who don't want to set up nbgrader.

![The grading mode: one subpart for every student, the answer next to the key, the flag, the code](docs/img/grading.png)

- Students answer in a notebook by assigning **answer variables** (`e1a_rank = ...`); they may write any code.
- cellmark appends a **grader cell** to each submission and runs it headless in the student's own kernel.
  The grader checks answers **by their properties** (any basis of the right space, any solution of the system...),
  accepts many formats, gives **carry-forward** credit for answers consistent with the student's own earlier
  answers, and flags anything unusual for a human reviewer.
- Points come from `config.json` and are applied afterwards, so weights can change without re-running anything.

> **Status: alpha (0.1.0).** The grading core comes from scripts used on real exams; the site, the grading mode
> and the config editor are new. Expect changes, and look over the marks before publishing them.

## Is it for you?

cellmark fits exams where each answer is a value: a number, a vector, a matrix, a basis, a list of booleans, an
expression. Students write whatever code they like; the grader reads only the answer variables, and runs in the
student's own kernel, so it sees exactly what the student's notebook computed.

- **Compared with nbgrader**: nbgrader manages the whole assignment cycle (release, collection, a database, the
  formgrader) and expects notebooks authored with its cell metadata. cellmark only grades: the exam is a plain
  notebook, and the grader is a separate file that you can fix and run again after the exam.
- **Not a fit** for grading programs with unit tests, or long written answers. Parts like these can be marked
  by hand in the grading mode, but cellmark does nothing more for them.

## Quick start

From a clone of this repository:

```sh
pip install -e ".[dev]"          # Python 3.10+; examples need a Jupyter kernel (python3 with numpy)
cd examples/python-numpy
cellmark test                    # solutions, blank template and test submissions, compared with tests/expected.json
cellmark try exam_solutions.ipynb
cellmark all --dir tests/submissions   # grade a folder of <id>.ipynb files
cellmark serve                   # the site, with the grading mode saving as you go
```

For your own exam:

```sh
cellmark init my-exam --notebook exam.ipynb --solutions exam_solutions.ipynb
```

(See [docs/getting-started.md](docs/getting-started.md) for installing and kernels.)

`cellmark init` reads the notebook and finds the exercises and parts (headings in English, Catalan, Spanish,
French, German, Italian or Portuguese, or cell tags `section:1a`), the answer variables of each part
(`e1a_rank = None`, `exercise_1_a = ...`), the student ID and name variables, and the kernel. It asks for the rest
(points, title...; `--yes` takes the defaults) and writes `config.json`, a `grader.py` with one stub per subpart,
and `tests/`. Or start from a working template: `cellmark init my-exam --template sage` (or `python`).
`config.json` can also be edited in a form, the site's `config.html`: under `cellmark serve` it saves after
checking it, and from disk it downloads the new file.

`cellmark all` (or `cellmark report`, after changing points or the review) writes:

- `site/`: the teacher's site, which also works opened from disk or a shared drive. `index.html` is an overview of
  every student, with flags; `student.html` shows one student: marks, flags, answers next to the keys, the code of
  each part highlighted (the student's own lines stand out from the template's), and the full notebook. It also
  has `stats.html` and `reports/`, the student-facing reports, which never show flags. **The site contains names,
  IDs, grades and code: share it only through something with access control.**
- `output/`: `grades.csv` (id, grade), `summary.csv` (points per part, flags), and `feedback.zip` (the reports,
  named after each submission's original file, ready for Moodle's "upload multiple feedback files").

## Reviewing: the grading mode

`site/grade.html` goes through what needs a human (flags not yet reviewed, manual parts), by question or by
student, showing the answer, the key, the notes and the student's code for that part. Set points, accept the
automatic mark, comment for the student, apply a mark to every identical answer, undo, all from the keyboard.

Edits are saved by `cellmark serve` straight into `review/review.json`; or, with no server (the site opened from
a shared drive), kept in the browser and exported to a file that `cellmark import-review` merges. Merging never
overwrites silently: conflicts between reviewers are reported. Details: [docs/reviewing.md](docs/reviewing.md).

Experimental and off by default: *Try in Sagebrush* links open a student's code, up to any part, in
[Sagebrush](https://sagebrush.space), a notebook that runs Python and much of Sage in the browser, to try
changes without leaving the site ([details](docs/reviewing.md#experimental-try-in-sagebrush)).

| | | |
|---|---|---|
| [![Overview](docs/img/overview.png)](docs/img/overview.png) | [![Student page](docs/img/student.png)](docs/img/student.png) | [![Config editor](docs/img/config.png)](docs/img/config.png) |
| The overview: one cell per part, with flags still to review. | A student: answers next to the keys, the code of each part. | The config editor, for those who'd rather not edit JSON. |

## Writing a grader

A grader is a Python file with one check per subpart; the check libraries do the heavy lifting:

```python
CHECKS = [
    check("1a", "rank", "e1a_rank", lambda v, k, ctx, out: check_int(v, k["rank"], out), key=lambda k: k["rank"]),
    check("1c", "solution", "e1c_solution", lambda v, k, ctx, out: check_solution(v, k["A"], k["b"], out),
          params_dependent=True),
]
```

Writing graders by hand works. **LLM assistance is recommended**: give your coding agent
[docs/llm/GRADER_AUTHORING.md](docs/llm/GRADER_AUTHORING.md) (ready-made prompts in
[docs/llm/prompts.md](docs/llm/prompts.md)). It writes the grader and fictional test students, iterates with
`cellmark test`, and hands you a policy table to approve: you sign off on the policy, not the code.

Complete exams with graders and test students: [examples/linear-algebra-sage](examples/linear-algebra-sage),
[examples/python-numpy](examples/python-numpy), and [examples/orthogonality-sage](examples/orthogonality-sage),
whose grader an LLM agent wrote from the docs alone.

## Documentation

| | |
|---|---|
| [Getting started](docs/getting-started.md) | Install, kernels, the examples, your first exam, commands. |
| [Writing an exam notebook](docs/exam-authoring.md) | The conventions that make a notebook gradable, and what to avoid. |
| [The grader](docs/grader-cell.md) | Checks, keys, params, carry-forward, flags, how the grader cell runs. |
| [Check library reference](docs/checks-reference.md) | Every function of `checks_py`, `checks_numpy`, `checks_sage`. |
| [Testing a grader](docs/testing-a-grader.md) | `cellmark test`, `expected.json`, writing test students, `cellmark try`. |
| [Configuration](docs/configuration.md) | Every key of `config.json`, and the config editor. |
| [Reviewing](docs/reviewing.md) | The site, the grading mode, saving, several reviewers. |
| [Moodle and other platforms](docs/lms-moodle.md) | Intake, class lists, grades and feedback files. |
| [Student data](docs/privacy.md) | What is where, and what to share with whom. |
| [For LLM agents](docs/llm/GRADER_AUTHORING.md) | Instructions for an agent writing a grader. |

## Contributing

Issues and pull requests are welcome. Set up with `pip install -e ".[dev]"`, then check with `ruff check .` and
`pytest -q`. [AGENTS.md](AGENTS.md) describes the layout and the conventions, for people and coding agents alike.

## License

MIT: see [LICENSE](LICENSE). Changes: [CHANGELOG.md](CHANGELOG.md).

The site bundles [MathJax](https://www.mathjax.org) 3.2.2, unmodified, under the Apache License 2.0
([src/cellmark/site/assets/mathjax/](src/cellmark/site/assets/mathjax/)).
