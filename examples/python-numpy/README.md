# Example: linear algebra with NumPy

A small 10-point exam on the plain `python3` kernel (numpy needed in it): ranks, consistent systems, a
solution of a system, eigenvalues and an eigenvector matrix. It is the quickest way to try cellmark without
Sage, and it is what CI runs end to end.

```sh
cellmark test
cellmark try tests/submissions/100024.ipynb
cellmark all --dir tests/submissions   # -> output/grades.csv, output/summary.csv
```

Numerical answers are compared with tolerances (`checks_numpy`), never exactly. The grader (`grader.py`) shows
properties instead of fixed keys (any solution of Ax = b₁, any eigenvector matrix), carry-forward from the
student's own P (2d, flag `CONSISTENCY`), parameters per student (Δ, `PARAMS_MISMATCH`), unusual formats
(`FORMAT_ALT`), typed answers with no code (`NO_CODE`) and a manual part (1d).
