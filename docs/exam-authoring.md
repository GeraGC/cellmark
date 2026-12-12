# Writing an exam notebook

cellmark asks little of the exam notebook. Students write any code they like. What makes the notebook
gradable is a handful of conventions: the student's ID and name in fixed variables, recognisable exercise and
part headings, and the final answers in fixed **answer variables**.

The templates follow all of these conventions (`cellmark init my-exam --template sage`, or `python`). So do the
examples in `examples/`.

## The structure

```text
# Exam title                                    markdown: instructions
NAME = ""  SURNAME = ""  STUDENT_ID = ""         code: the header cell
Delta = ...                                      code: personalised data, if any (from STUDENT_ID)

## Exercise 1: Linear systems                    markdown: statement and data
A = matrix(QQ, [...])                            code: the data, ready to use

**Part (a):** Compute the rank of A.             markdown
# Code                                           code: the student's work
**Answer:** assign your answer below.            markdown
########################                         code: the answer cell
e1a_rank = None
########################
show(e1a_rank)
```

### The header

- **The student ID variable** (`STUDENT_ID`; config `students.id_var`). Submissions are identified by the file
  name or the class list, so the typed ID is only a cross-check. A wrong or empty one gives a flag
  (`ID_MISMATCH`, `ID_EMPTY`), and with personalised data the grader also checks the answers against the typed
  ID.
- **Name variables** (`NAME`, `SURNAME`; config `students.name_vars`). They are used for the student's name when
  there is no class list.
- **Personalised data** (optional). For example Δ, the last digit of the ID, computed in the notebook so students
  can't get it wrong:

  ```python
  Delta = Integer(str(STUDENT_ID).strip()[-1]) if str(STUDENT_ID).strip() else 0
  ```

  The grader computes the same thing in `params()`. Make sure every value of Δ gives a sensible exercise (no
  zero spaces, no division by zero, the same kind of answer).

### Exercises and parts

cellmark splits the notebook into sections by markdown headings, using the regular expressions in config
`structure`. By default these are:

- an exercise heading: `## Exercise 1` (any heading level, or `**Exercise 1**`);
- a part heading: `**Part (a):**` (or `### Part (a)`).

`cellmark init` also recognises headings in Catalan, Spanish, French, German, Italian and Portuguese, and
writes the matching patterns into the config. Instead of headings, you can tag a cell `section:1a`: that cell
and the ones after it belong to part 1a.

Sections matter for three things: the code shown for each part in the site, the statement shown in the
student's report, and the `NO_CODE` check.

### Code cells and answer cells

Each part has at least one code cell for the student's work, then an **answer cell** that assigns the final
answers:

```python
############################################################
e1b_kernel_basis = None
e1b_kernel_dim = None
############################################################
show(e1b_kernel_basis)
```

- **Name answers by part**: the config's `structure.answer_prefix` (default `e{part}_`, as in `e1a_`) followed by
  a descriptive name. `{ex}` and `{letter}` are also available: `exercise_{ex}_{letter}` gives
  `exercise_1_a`. `cellmark init` detects the scheme from your notebook.
- **One variable per thing asked.** If a part asks for a basis and a dimension, use two variables, and two
  subparts in the config.
- **Say what form you expect** in the statement ("a list of three booleans", "a matrix whose columns are..."),
  but accept more in the grader: students will give the space instead of a basis, rows instead of columns, or
  `"yes"` instead of `True`. The check library takes care of most of this.
- **Initialise answers to `None`.** `None`, `""` and empty containers count as blank.
- **Show the answer** after the `####` line (`show(...)` or `print(...)`), so students see what they submit.

### The data

Put the exercise data in a code cell right after the statement (`A = matrix(QQ, ...)`). Students then don't need
to type it, and the grader doesn't have to guess what they typed. The `NO_CODE` check ignores lines identical to
the template and plain data definitions, so copying the data doesn't count as working.

## Things to avoid

- **Answers that can legitimately be empty**, like a basis of the zero subspace or the solutions of an
  inconsistent system. An empty answer can't be told apart from a blank one. Choose data where the answer isn't
  empty, or also ask for the dimension or the number of solutions.
- **Answers that must be typed exactly** ("write the general solution as a string"). Ask for objects (vectors,
  matrices, lists), or make the part manual.
- **Irrational or floating-point surprises** in a Sage exam. Choose data with rational eigenvalues, or say
  "over the reals" and check over `AA` in the grader.
- **Very long computations.** Every notebook runs with a per-cell time limit (`run.cell_timeout`).
- **Re-using a variable name across parts** for different things. The grader sees only the final value after
  the whole notebook ran.
- **Answers that depend on randomness**, unless the seed is fixed in the template.

## The solutions notebook

Keep a solved copy of the exam (`exam_solutions.ipynb`) with a valid `STUDENT_ID`. `cellmark test` grades it and
expects full marks with no flags. It catches mistakes in the exam and in the grader alike. Set
`test.blank_id` in the config too: the blank template is then graded as well, and must come out blank.

## Before the exam

1. `cellmark init my-exam --notebook exam.ipynb --solutions exam_solutions.ipynb`, or edit a template.
2. Fill in the points in `config.json`, or in the site's `config.html`.
3. Write the grader, by hand or with an LLM's help ([llm/GRADER_AUTHORING.md](llm/GRADER_AUTHORING.md)).
4. Write test submissions and run `cellmark test` ([testing-a-grader.md](testing-a-grader.md)).
5. Hand out `exam.ipynb`.

The grader can still change after the exam: on the next run, cellmark re-runs only what is affected.
