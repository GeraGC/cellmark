"""Grader for <exam title>: start from this skeleton.

It runs in the student's kernel as plain Python (not preparsed): write ``**`` for powers and ``QQ(1)/2`` for
fractions. Every name used below (check, check_int, check_basis, example, QQ, matrix...) is provided by cellmark's
libraries ("sage" in config.json); the import is only for editors. See examples/linear-algebra-sage/grader.py
for a complete exam, and docs/ for the guide (LLM assistance is recommended for this file).
"""
if "__cellmark_injected__" not in globals():
    from cellmark.graderlib.api_sage import *  # noqa: F403


def params(student_id):
    """Personalised data. Delete params (and params_dependent below) if every student has the same exam."""
    return {"delta": int(str(student_id)[-1])}


def keys(p):
    """Reference data for one student, computed from params: never paste answers by hand."""
    d = p["delta"]
    A = matrix(QQ, [[1, 2, d], [2, 4, 2 * d]])
    return {"A": A, "kernel": A.right_kernel()}


CHECKS = [
    # check(part, subpart, answer variable, check function, key=what to show as the solution)
    # A check function is fn(value, keys, ctx, out) -> score in [0, 1]; it may raise Format for unreadable answers.
    check("1a", "rank", "e1a_rank", lambda v, K, ctx, out: check_int(v, K["A"].rank(), out),
          key=lambda K: K["A"].rank(), params_dependent=True),
    # Non-unique answers are checked by their properties: any basis of the kernel is right.
    check("1b", "basis", "e1b_kernel_basis", lambda v, K, ctx, out: check_basis(v, K["kernel"], out),
          key=lambda K: example(K["kernel"].basis()), params_dependent=True),
    check("1b", "dim", "e1b_kernel_dim", lambda v, K, ctx, out: check_int(v, K["kernel"].dimension(), out),
          key=lambda K: K["kernel"].dimension()),
    # Graded by hand: the answer is recorded for the reviewer.
    check("2a", "explanation", "e2a_explanation", manual=True),
]
