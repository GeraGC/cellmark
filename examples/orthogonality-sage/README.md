# Example: orthogonality and least squares with SageMath

A 10-point exam in three exercises: determinants, orthogonal projection (Gram–Schmidt), and a least-squares
line. Each student's data depends on Δ, the last digit of their student ID.

This grader was written by an LLM agent that had only cellmark's documentation
([docs/llm/GRADER_AUTHORING.md](../../docs/llm/GRADER_AUTHORING.md)), the exam, the solutions and the config
written by `cellmark init`. It was then tidied up to use library checks that were added as a result. The
agent's policy table, which a teacher would approve, is below.

```sh
cellmark test                        # add --kernel NAME if your Sage kernel isn't called "sagemath"
cellmark try tests/submissions/300035.ipynb
```

| Subpart | Accepted (flagged) | Partial | Carry-forward |
|---|---|---|---|
| 1a det(B) | the integer, also as a numeric string | – | – |
| 1b values of t | the set {−2, 1}, any order, repetitions ignored | – | – |
| 2a orthogonal basis of U | **any** orthogonal basis (checked by property); columns of a matrix (FORMAT_ALT) | – | – |
| 2b projection of v | the vector, or a list | – | – |
| 2c distance | the **exact** value in any form (`sqrt(61/2)`, `sqrt(122)/2`); a decimal scores 0 (FORMAT_ALT) | – | from the student's own projection (2b): CONSISTENCY |
| 3a AᵀA, Aᵀy | the matrix and the vector, or lists | – | – |
| 3b coefficients (a, b) | the vector, or a list | – | the solution of the student's own normal equations (3a): CONSISTENCY |
| 3c explanation | graded by hand | | |

What it shows besides the other examples:

- **Library checks for exact numbers and orthogonality**: `check_exact_number` and `check_orthogonal_basis`.
- **Carry-forward that knows about wrong IDs**: a student who used another ID's data gets `PARAMS_MISMATCH`, not a
  misleading `CONSISTENCY`. See `typed_id_keys` in `grader.py`.
- **A test student with an infinite loop**: 300057 costs `run.cell_timeout` seconds every time it runs again.
