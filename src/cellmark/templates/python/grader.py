"""Grader for <exam title>: start from this skeleton.

It runs in the student's kernel as plain Python. Every name used below (check, check_int, check_solution,
example...) is provided by cellmark's libraries ("numpy" in config.json); the import is only for editors.
See examples/python-numpy/grader.py for a complete exam, and docs/ for the guide (LLM assistance is recommended
for this file).
"""
if "__cellmark_injected__" not in globals():
    from cellmark.graderlib.api_numpy import *  # noqa: F403

import numpy as np


def params(student_id):
    """Personalised data. Delete params (and params_dependent below) if every student has the same exam."""
    return {"delta": int(str(student_id)[-1])}


def keys(p):
    """Reference data for one student, computed from params: never paste answers by hand."""
    d = p["delta"]
    A = np.array([[1, 2, d], [2, 4, 2 * d]], dtype=float)
    b = np.array([1, 2], dtype=float)
    return {"A": A, "b": b, "rank": int(np.linalg.matrix_rank(A)), "x": np.linalg.lstsq(A, b, rcond=None)[0]}


CHECKS = [
    # check(part, subpart, answer variable, check function, key=what to show as the solution)
    # A check function is fn(value, keys, ctx, out) -> score in [0, 1]; it may raise Format for unreadable answers.
    check("1a", "rank", "e1a_rank", lambda v, K, ctx, out: check_int(v, K["rank"], out), key=lambda K: K["rank"]),
    # Non-unique answers are checked by their properties: any solution of Ax = b is right.
    check("1b", "solution", "e1b_solution", lambda v, K, ctx, out: check_solution(v, K["A"], K["b"], out),
          key=lambda K: example(np.round(K["x"], 4)), params_dependent=True),
    # Graded by hand: the answer is recorded for the reviewer.
    check("2a", "explanation", "e2a_explanation", manual=True),
]
