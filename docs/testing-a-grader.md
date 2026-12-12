# Testing a grader

A grader is code that will mark real students, so test it before the real submissions arrive. cellmark has two
commands for this:

- **`cellmark test`** grades the solutions notebook, the blank template, and a folder of test submissions, and
  compares the results with what you expect. Run it after every change.
- **`cellmark try NOTEBOOK`** grades one notebook and prints what the grader saw, subpart by subpart.

Both run the real pipeline (prepare, run in the kernel, collect, mark) in `work/test/` or a temporary folder.
They never touch `work/`, `review/` or `site/`.

## cellmark test

```text
$ cellmark test
== running 8 test notebook(s) in .../examples/python-numpy/work/test
== results
  ok   100008 (solutions)
  ok   100009 (blank template)
  ok   100013 (right answers in unusual formats)
  ok   100024 (typical mistakes)
  FAIL 100035 (invalid P, D consistent with some eigenbasis (carry-forward))
       2d.D: score 0 (expected 1)
       2d.D: status wrong (expected own)
    2d.D             wrong      0/1
        answer: array([[6., 0., 0.], ...
        note: D should be diagonal, with the eigenvalues of M on the diagonal.
  ok   100046 (typed someone else's ID; 1b only right with that ID's parameters)
  ok   100057 (an infinite loop and a syntax error before exercise 1)
== 6 passed, 1 failed
```

(That failure is made up for the example: the grader's carry-forward branch had been removed.)

It checks that:

- **the solutions notebook** (`test.solutions`) gets full marks on every automatic subpart, with no flags;
- **the blank template** (graded as `test.blank_id`) comes out blank or undefined everywhere, with no subpart
  flags (student-level flags such as `ID_EMPTY` are expected there, and not checked);
- **every notebook in `test.submissions`** (`<id>.ipynb`) matches its entry in `test.expected`.

Only changed notebooks run again, so the loop is quick. `--force` runs them all, `-v` prints every subpart, and
`--kernel NAME` picks another kernel.

## expected.json

```json
{
  "100024": {
    "about": "typical mistakes",
    "subparts": {
      "1a.rank":       {"score": 0, "status": "wrong", "flags": []},
      "1b.consistent": {"score": 0.6666667, "status": "partial", "flags": ["NO_CODE"]},
      "2d.D":          {"score": 1, "status": "own", "flags": ["CONSISTENCY"]}
    },
    "others": {"score": 1, "flags": []},
    "flags": [],
    "total": 7.5
  }
}
```

| Field | Meaning |
|---|---|
| `about` | What the notebook exercises (printed). |
| `subparts["1a.rank"].score` | The automatic mark as a fraction of the subpart's maximum, **after** carry-forward (tolerance 1e-6). |
| `.status` | The automatic status, or a list of accepted ones: `correct`, `partial`, `own` (carry-forward), `wrong` (also for answers the check couldn't read, which have a `FORMAT` flag), `blank`, `undefined`, `missing` (no check for it), `pending` (manual). |
| `.flags` | The **exact** set of flag codes. `[]` means "no flags". Leave it out to not check flags. |
| `others` | What every subpart not listed must satisfy. Manual subparts are skipped. |
| `flags` | The exact set of student-level flags: `ID_EMPTY`, `ID_MISMATCH`, `RUN_ERROR` (the notebook couldn't run at all), `NO_OUTPUT`. A student cell that raises or times out is not a flag: the notebook goes on, and the site counts the cell errors. |
| `total` | The total points (tolerance 0.005). |

Keys starting with `_` are ignored, so you can leave comments in the file.

A student who typed someone else's ID:

```json
"100046": {"about": "typed 100041 (Δ = 1) in a file named 100046 (Δ = 6)",
           "subparts": {"1b.consistent": {"score": 1, "status": "own", "flags": ["PARAMS_MISMATCH"]}},
           "others": {"score": 1, "flags": []},
           "flags": ["ID_MISMATCH"]}
```

## Writing test submissions

Test submissions are fictional students. Each one exercises some of the grader's decisions. Five or six
students usually cover an exam:

1. **Right answers in unusual formats**: rows instead of columns, the space instead of a basis, a dict, strings
   like `"yes"`, a factored polynomial, a different but valid basis or eigenvector, a non-canonical solution.
   They should all get full marks, with `FORMAT_ALT` where the grader flags the format.
2. **Typical mistakes**: a wrong rank, a dependent "basis", a sign error, a transposed matrix, a partially wrong
   list. Expect the right partial credit and a useful note.
3. **Carry-forward**: an early mistake, followed by answers that are right for that mistake. Expect `own` and
   `CONSISTENCY` where you set it.
4. **A wrong ID**: someone else's `STUDENT_ID` typed in the notebook, with answers right for that ID's data.
   Expect `ID_MISMATCH` and `PARAMS_MISMATCH` on the params-dependent subparts.
5. **Garbage and crashes**: strings where matrices are expected, a cell that raises, an answer variable that
   is never defined, a cell that loops forever (if your timeout is short). Expect `FORMAT`, `undefined`, and
   no `ERROR` flags. An `ERROR` flag means the grader crashed.
6. **Typed answers with no code**, if `NO_CODE` matters for your exam.

A test student with an infinite loop costs `run.cell_timeout` seconds (60 by default) every time it runs.
Only changed notebooks run again, so this is paid once per change to that student or to the grader.

The easiest way to make them is a small script that copies the solutions notebook and replaces answer cells.
The examples have one (`tests/make_test_submissions.py`), so the test students can be rebuilt after the exam
changes. Its `answers(nb, e1a_rank="4")` helper finds the line `e1a_rank = ...` wherever it is, so it works on
any notebook. To replace a whole cell (the header, a code cell), it uses cell ids: notebooks saved by recent
Jupyter versions have them in each cell's metadata. Give the cells you want to change readable ids, or find
them by their content. Give each one a fixed ID that matches `students.id_pattern`, with a last digit that gives the Δ you
want.

When a test fails, decide which side is wrong. Sometimes it is the expectation: the examples' own test students
showed that the eigenbasis chosen happened to be symmetric (so rows and columns were the same), and that a
typo'd matrix still had the right generalised inverse. Fix the grader or fix `expected.json`, never both
without understanding why.

## cellmark try

```text
$ cellmark try tests/submissions/100024.ipynb
== 100024.ipynb graded as 100024
    1a.rank          wrong      0/1
        answer: 4
        note: The expected value is 3.
    1b.consistent    partial    1/1.5  [NO_CODE: typed answer, no code]
        answer: [True, True, True]
        note: Wrong for: b2.
    1c.solution      wrong      0/1.5
        answer: [1, 1, 1, 1, 1]
        note: It is not a solution of the system.
    1d.general       pending    0/1
  ...
    2c.P             wrong      0/1.5
        note: Not eigenvectors: (4, 1, 1), (1, 4, 1), (1, 1, 4)
    total 2 / 10 (provisional)
```

It uses the ID typed in the notebook, or the file name, or `--id`. `--keep` keeps the executed notebook, so you
can open it and see the grader cell's output.

Use it on a real submission that surprised you, or on a notebook you just wrote to test one idea.

## In CI

`cellmark test` returns a non-zero exit code when something fails, so it can run in CI. The repository's own
CI runs the NumPy example end to end. See `.github/workflows/ci.yml`.
