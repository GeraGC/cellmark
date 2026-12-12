# The grader

The grader is the file (`grader.py` by default) that says how each answer is checked. cellmark appends it to
every submission as a last, hidden code cell. That cell runs in the student's own kernel, after all their
cells, and reports one record per subpart. Points are **not** decided here: the grader returns a score
between 0 and 1 for each subpart, and `config.json` turns scores into points later. Changing points never
needs a re-run.

You can write a grader by hand. Writing one with an LLM's help is recommended. In that case, give the LLM
[llm/GRADER_AUTHORING.md](llm/GRADER_AUTHORING.md), which builds on this page, and check what it writes with
[`cellmark test`](testing-a-grader.md).

- [What a grader contains](#what-a-grader-contains)
- [The check function](#the-check-function)
- [Personalised data: params and keys](#personalised-data-params-and-keys)
- [Carry-forward](#carry-forward)
- [Manual subparts](#manual-subparts)
- [What the student and the reviewer see](#what-the-student-and-the-reviewer-see)
- [How the grader cell runs](#how-the-grader-cell-runs)
- [Rules and pitfalls](#rules-and-pitfalls)

## What a grader contains

```python
if "__cellmark_injected__" not in globals():       # only for editors and `python grader.py`
    from cellmark.graderlib.api_numpy import *      # api_python, api_numpy or api_sage

import numpy as np

def params(student_id):                             # optional: personalised data
    return {"delta": int(str(student_id)[-1])}

def keys(p):                                        # optional: reference data for one student
    A = np.array([[1, 2], [3, p["delta"]]], dtype=float)
    return {"A": A, "rank": int(np.linalg.matrix_rank(A))}

CHECKS = [                                          # required: one check per subpart
    check("1a", "rank", "e1a_rank",
          lambda v, k, ctx, out: check_int(v, k["rank"], out),
          key=lambda k: k["rank"], params_dependent=True),
]
```

`CHECKS` lists the subparts in exam order:

```python
check(part, sub, var, fn=None, key=None, manual=False, params_dependent=False, label=None)
```

| Argument | Meaning |
|---|---|
| `part` | The part, as in `config.json` `parts` (`"1a"`). |
| `sub` | The subpart, as in that part's `subparts` (`"rank"`). A part without subparts in the config has one subpart, `"_"`. |
| `var` | The answer variable the student assigns (`"e1a_rank"`). Several checks may read the same variable, e.g. one per item of a list. |
| `fn` | `fn(value, keys, ctx, out) -> score`: see below. Not needed with `manual=True`. |
| `key` | The solution to show the student and the reviewer: an object, a `Latex` string, or a function of the keys (`lambda k: k["rank"]`). Only a plain Python function is called; a Sage polynomial (which is callable) is shown as it is. |
| `manual` | No automatic check: the answer and the key are recorded, and a human grades it. |
| `params_dependent` | The right answer depends on `params()`. See [ID mismatches](#id-mismatches). |
| `label` | A label for this subpart, when the config has none. |

Every `(part, sub)` in the config's `parts` needs exactly one check. A subpart that has no check is reported as
`missing`.

## The check function

```python
def fn(value, keys, ctx, out):
    ...
    return score            # 0..1; values outside are clamped, NaN is 0
```

- **`value`** is what the student's answer variable holds after their whole notebook ran. It may be anything:
  a number, a string, a list of strings, a Sage subspace, a numpy array, a dict. A blank value (`None`, `""`,
  or an empty list, tuple, set or dict) never reaches `fn`: it is recorded as `blank`. A variable that was
  never defined is recorded as `undefined`.
- **`keys`** is what `keys(params)` returned for this student (or the params, if there is no `keys()`).
- **`ctx`** is a dict shared by all checks of one student, in `CHECKS` order:
  - `ctx["ns"]`: the student's namespace. Use it to read another answer variable, as in
    `ctx["ns"].get("e2a_basis_W")`.
  - `ctx["params"]`, `ctx["keys"]`.
  - `ctx["score"][(part, sub)]`: the score of each check that already ran.
  - `ctx["notebook_id"]`: the ID typed in the notebook (`None` if blank). `ctx["rerun"]` is `True` on the
    second run after an ID mismatch, with the typed ID's params (see [ID mismatches](#id-mismatches)).
  - Anything you store in it. Checks that read the student's own basis write it with `save_as="P"`, and a
    later check reads `ctx.get("P")`.
- **`out`** collects everything besides the score:

| | |
|---|---|
| `out.note(text)` | A note **for the student**, shown in their report next to the answer: say what is wrong, briefly. Write notes in the exam's language. |
| `out.flag(code, message)` | A flag **for the reviewer**, never shown to students. See [flags](#flags). |
| `out.key = x` | The solution to show, when it depends on the answer (e.g. the right matrix for the student's own P). Default: the check's `key`. |
| `out.own = s` | Carry-forward score: what the answer is worth when judged with the student's own earlier answers. See [carry-forward](#carry-forward). |
| `out.own_key = x` | The solution computed from the student's own data, shown next to the right one. |
| `out.shown = x` | What to show as the student's answer, when not the variable itself (e.g. one item of a list). |

### Format and errors

Raise `Format(message)` when the answer is in a form the check cannot read, like a string where a matrix was
expected. The subpart scores 0 (status `wrong`) and gets a `FORMAT` flag, which puts it in the reviewer's
queue: the reviewer decides. The library's
`as_*` readers raise `Format` themselves, so most checks never need to.

Any other exception scores 0 with an `ERROR` flag, and the other checks still run. An `ERROR` flag on a
reasonable answer is a bug in the grader: `cellmark test` will show it.

### Flags

Flags tell the reviewer where to look. They never change a score by themselves. Standard codes:

| Code | Set by | Meaning |
|---|---|---|
| `FORMAT` | `Format`, readers | Answer in a format the check can't read: score 0 until reviewed. |
| `FORMAT_ALT` | checks | Accepted, but in an unusual format: rows instead of columns, the space instead of a basis, a dict. Worth a glance. |
| `CONSISTENCY` | your checks | Only right with the student's own earlier answers, or not checkable against them. |
| `ERROR` | runtime | The check crashed. |
| `PARAMS_MISMATCH` | runtime | Right only with the params of the ID typed in the notebook. |
| `NO_CODE` | cellmark | The part's answers are typed values with no code that computes anything. |
| `AUTO_CHANGED` | cellmark | The automatic mark changed after a reviewer reviewed it (the grader was fixed). |

Student-level flags: `ID_EMPTY`, `ID_MISMATCH`, `RUN_ERROR` (the notebook could not run) and `NO_OUTPUT` (the
grader cell produced nothing).

Your own codes are fine too, for example `CONVENTION` when P was given instead of P⁻¹. Declare them in
`config.json` `flags`, with a one-line description, so the site can explain them:

```json
"flags": {"CONVENTION": "3b.7: gave P (from P to the canonical basis) instead of P⁻¹"}
```

## Personalised data: params and keys

When each student's data depends on their ID (say Δ, the last digit), define:

- `params(student_id) -> dict`: small JSON-able data such as `{"delta": 7}`. It is stored with the results.
- `keys(params) -> anything`: every reference value for that student, **computed** from the params (never
  typed in by hand). Every check receives it.

Without `params()`, the params are `{}`. Without `keys()`, checks receive the params.

Data that is the same for everyone can be module-level constants (`M = matrix(QQ, ...)`), computed once.

### ID mismatches

cellmark grades with the ID from the file name or the class list. If the notebook's ID variable says something
else:

- the student gets an `ID_MISMATCH` flag (`ID_EMPTY` if it is blank);
- every check marked `params_dependent=True` runs again with the params of the typed ID;
- if that gives a better score, the subpart gets `PARAMS_MISMATCH` and carry-forward credit (`own_score`).

A carry-forward check also runs on the first run, with the file's params. There, a student who used the typed
ID's data looks like someone who made an early mistake, so the check may give `own` credit and a `CONSISTENCY`
flag. To avoid the misleading flag, compare the student's data with the typed ID's keys first:
`ctx["notebook_id"]` gives the typed ID, and `keys(params(ctx["notebook_id"]))` its data.

So mark **every** check whose right answer depends on the params as `params_dependent=True`. That includes
checks that only use part of them. For example, a rank that happens to be the same for every Δ is not
dependent, but the consistency of a system with Δ in the right-hand side is.

## Carry-forward

When a part builds on an earlier one, a student who got the earlier part wrong can still be right *given their
own answer*. The check then:

1. scores the answer against the right data (0 if it doesn't match);
2. re-checks it against the student's own earlier answer, and sets `out.own` to that score;
3. optionally sets `out.own_key`, and adds a note, a `CONSISTENCY` flag, or both.

The subpart then earns `own × marking.carry_forward_fraction` (default 1.0) when that is more than the plain
score, with status `own`. Set the fraction to 0 to turn carry-forward off, or to 0.5 for half credit.

```python
def chk_D(value, k, ctx, out):
    D = as_array(value)
    P = ctx.get("P")                     # saved by 2c's check_eigenvector_matrix(..., ctx=ctx, save_as="P")
    if P is not None:                    # the student's P is valid: D must be P⁻¹MP for *their* P
        Pm = np.array(P).T
        out.key = np.linalg.inv(Pm) @ k["M"] @ Pm
        return 1 if allclose(D, out.key) else 0
    if is_diagonal_with_eigenvalues(D):  # their P is not valid, but D fits some valid P
        out.own = 1
        out.flag("CONSISTENCY", "P (2c) is not valid; D is diagonal with the eigenvalues")
        return 0
    return 0
```

Use a fresh, scratch `Out()` (no arguments) when re-checking with other data, so that notes about the other
data don't reach the student. Notes from the first check stay: the student then reads both "This is not the
distance from v to U." and "Consistent with your projection of part (b).", which is accurate. To leave out
the first note, pass `wrong_note=""` to the library check, or check with a scratch `Out()` first and copy only
what you want into `out`. `with_own_A` in `examples/linear-algebra-sage/grader.py` shows this for a whole exercise.

## Manual subparts

`check("1f", "general", "e1f_general_solution", manual=True, key=general_solution)` records the student's
answer and the key for the reviewer. The subpart is `pending` (and the grade provisional) until someone grades
it in the [grading mode](reviewing.md). You can also mark a part or subpart `"manual": true` in the config.

Use manual subparts for answers that are hard to check automatically: a general solution written as text, a
justification, a proof sketch. Don't use them to avoid writing a check.

## What the student and the reviewer see

| | Student report | Reviewer (site) |
|---|---|---|
| The answer | rendered as LaTeX (`out.shown`, or the variable) | the same, plus `repr` and the part's code |
| The key | `out.key` or the check's `key` | the same, plus `own_key` |
| Notes | yes | yes |
| Flags | **never** | yes |
| Score and status | points | points, automatic status, carry-forward |

`to_latex(x)` renders answers and keys. Sage objects use Sage's `latex()`, numpy arrays and Python containers
have their own rendering, and plain strings appear as text. To show something specific, pass a
`Latex(r"...")` string. For answers that are not unique, show an example: `key=example(V.basis())` prints
"e.g." before it.

The notes' default wording comes from the exam language's message catalogue (`msg("not_independent")`). Your
own notes are plain strings: write them in the language of the exam.

## How the grader cell runs

1. `cellmark prepare` copies each submission and appends one hidden cell (tagged `cellmark-grader`). Every code
   cell gets the `raises-exception` tag, so a failing student cell doesn't stop the notebook.
2. The cell contains the runtime, the check libraries listed in `config.json` `grader.libs`, and your grader,
   as strings. It runs them with `exec` in a **fresh namespace**, so student variables can't clash with the
   grader's, and sets `__cellmark_injected__ = True` there.
3. It reads the student's namespace, runs `CHECKS` in order, and displays one result (MIME type
   `application/vnd.cellmark+json`). `cellmark collect` reads that result.

The cell is rebuilt automatically when the grader, the libraries, the language or the kernel change. A
fingerprint is stored in each prepared notebook, so `cellmark run` re-runs exactly what changed.

Libraries:

| `grader.libs` | Brings | Editor import |
|---|---|---|
| (always) | runtime + `checks_py` | `api_python` |
| `"numpy"` | `checks_numpy` | `api_numpy` |
| `"sage"` (the default for Sage kernels) | `checks_sage` | `api_sage` |

The editor import line at the top of a grader only matters outside the kernel (editors, linters,
`python grader.py`). Inside the kernel the names are already there.

## Rules and pitfalls

- **The grader is plain Python, even in a Sage kernel.** It is never preparsed:
  - write `**` for powers (`^` is XOR);
  - write `QQ(1)/4` for fractions (`1/4` is `0.25`);
  - write `matrix(QQ, ...)`, never bare `[1/2, ...]`.
- **Import the names you use** (`from sage.all import AA, latex`). Never rely on the student's: they may have
  overwritten `QQ`, `x` or `vector`. The libraries import their own.
- **Check properties, not a single key**, whenever the answer is not unique: any basis of the space, any
  solution of the system, any eigenvector, any generalised inverse.
- **Never compare floats exactly**: use `check_number`, `close`, `allclose`.
- **Compute keys from the data** in `keys()` or at module level. Never paste a number you computed elsewhere.
- **Mark `params_dependent=True`** on every check whose answer depends on the params.
- **Don't trust the answer's type.** Read it with the `as_*` helpers, which accept the usual formats and raise
  `Format` for the rest.
- **One check per subpart, in exam order.** Later checks may use what earlier ones put in `ctx`.
- **Avoid questions whose right answer can be empty** (a basis of the zero space): an empty answer looks the
  same as a blank one. Ask for the dimension too, or change the data.
- **A check must be fast.** It runs once per student (twice on ID mismatches), inside `run.cell_timeout`.
- **Keep notes short and about the answer**: "The vectors are not linearly independent." Don't tell the
  student the right answer in the note; the key is shown next to it anyway.

See [checks-reference.md](checks-reference.md) for every library function.
