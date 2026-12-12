# Example: linear algebra with SageMath

A complete 10-point exam in three exercises: matrices and linear systems, vector subspaces, diagonalisation.
Each student's data depends on Δ, the last digit of their student ID.

| What | Where |
|---|---|
| The exam, as students get it / solved | `exam.ipynb`, `exam_solutions.ipynb` |
| The grader | `grader.py` |
| Points, subparts, kernel, flags | `config.json` |
| Fictional students and what they must get | `tests/make_test_submissions.py`, `tests/expected.json` |

```sh
cellmark test                        # add --kernel NAME if your Sage kernel isn't called "sagemath"
cellmark try tests/submissions/200024.ipynb
cellmark all --dir tests/submissions # -> output/grades.csv, output/summary.csv
```

What the grader shows:
- **Answers checked by their properties**: any basis of V, any generalised inverse (A·G·A = A), any eigenvectors
  spanning the eigenspaces, any basis P of eigenvectors.
- **Many formats accepted**: a matrix of rows or columns, the space instead of a basis, dicts, strings like
  `"c, i, i"`, factored polynomials, `roots()` output... Unusual ones are accepted with a `FORMAT_ALT` flag.
- **Carry-forward**: Exercise 1 is re-checked with the student's own A from (a); 2d with their own basis of W;
  3b.6–7 with their own basis P. An answer consistent with an earlier mistake gets credit
  (`carry_forward_fraction` in the config), flagged `CONSISTENCY` where a reviewer should look.
- **Personalisation**: a student who typed someone else's ID gets `ID_MISMATCH`, and `PARAMS_MISMATCH` on the
  parts that are only right with that ID's Δ.
- **Typed answers with no code** (True/False lists, words) get `NO_CODE`.
- **A manual part** (1f): recorded for the reviewer, pending until graded.
- **An exam-specific flag**, `CONVENTION` (3b.7: P given instead of P⁻¹), declared in `config.json`.
