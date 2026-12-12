# Writing a cellmark grader: instructions for an LLM agent

You are helping a teacher write the grader for a notebook exam graded with cellmark. The grader decides who gets
credit for what, so the teacher must be able to read it, trust it, and sign off on its policy. Your job is to:

1. write `grader.py`: one check per subpart;
2. write fictional test students that exercise it, and `tests/expected.json`;
3. run `cellmark test` until it passes;
4. hand over a short policy table for the teacher to approve.

Read this whole file before starting. The reference for everything below is in `docs/grader-cell.md`
(protocol) and `docs/checks-reference.md` (library functions). Working graders are in
`examples/python-numpy/grader.py` (short) and `examples/linear-algebra-sage/grader.py` (carry-forward,
options, custom flags).

## Inputs

Read these first, in the exam folder:

| File | What to take from it |
|---|---|
| `exam.ipynb` | The statements, the data cells, the answer variables, what form each answer is asked in. |
| `exam_solutions.ipynb` | One correct answer per variable. Not *the* answer: many are not unique. |
| `config.json` | `parts` (the subparts you must check, their labels and points), `language` (for notes), `kernel.language`, `grader.libs`, `flags`, `students.id_var`, `test.*`. |
| `grader.py` | If `cellmark init` wrote it: one manual stub per subpart, with the part's statement in comments. Replace the stubs; keep the order. |
| `tests/` | Existing test students and expectations, if any. |

If a statement is ambiguous about what is accepted, or the solutions look wrong, **ask the teacher** before
encoding a policy. Don't guess silently. If the teacher can't answer during your session (you run
unattended), make the most reasonable choice, apply it, and list it under "decisions the teacher should
confirm" in the hand-over.

Never ask for, read or use real student submissions to write the grader. If the teacher gives you one that
confused the grader, work from it without repeating names or IDs.

## For each subpart, decide

Go through the subparts in `config.json` order. For each, answer these questions. Your answers become the policy
table at the end.

1. **What is being asked**: an object (number, vector, matrix, basis, subspace, polynomial, list of booleans,
   word, exact number), and from which data. Look for a library check first
   ([checks-reference.md](../checks-reference.md)): `check_vector`, `check_orthogonal_basis`,
   `check_exact_number` and the others already handle formats, notes and flags.
2. **Unique or not?** If several answers are right (any basis, any solution, any eigenvector, any generalised
   inverse, any P), check the **property**, never equality with the solutions notebook's value. Use the
   library: `check_basis`, `check_solution`, `check_generalized_inverse`, `check_eigenbasis`...
3. **Accepted formats.** What will students actually assign? Think of all of these: the object asked; a list
   instead of a vector; rows instead of columns; the space instead of a basis; a dict; a string (`"3"`, `"yes"`,
   `"c, i, i"`); `None` left in place; a Sage/numpy object of another type; floats in a Sage exam. Accept what is
   unambiguous. Use `FORMAT_ALT` when it's worth a glance, and raise `Format` when it is unreadable. The library
   readers (`as_*`) already do most of this, so prefer them to writing your own parsing.
4. **Partial credit.** Lists of items: usually the fraction right (`check_bool_list`, `check_word_list`). Several
   independent things in one variable: say how they combine. Otherwise 0 or 1. Don't invent partial credit the
   teacher didn't ask for. Propose it in the policy table instead.
5. **Dependencies.** Does this answer use an earlier answer of the same student (their A, their basis, their P)?
   Then add **carry-forward**:
   - save the student's earlier object in `ctx` (`save_as="P"`, or `ctx["own_A"] = ...` in the earlier check);
   - judge this answer against it; set `out.own` (and `out.own_key`) when it is right for their own data
     only;
   - flag `CONSISTENCY` when a human should look.

   Re-check with a scratch `Out()` so notes about other data don't reach the student. If there are params,
   don't let a student who used the typed ID's data get a `CONSISTENCY` flag for it: compare with
   `keys(params(ctx["notebook_id"]))` first ([grader-cell.md](../grader-cell.md#id-mismatches)).
6. **Personalised data.** If the right answer depends on `params()` (Δ...), compute the key in `keys(p)` and set
   `params_dependent=True` on the check. Every check that reads anything from `keys` that depends on the params
   needs it.
7. **Manual?** Only if it can't be checked reliably: free text, a justification, a general solution written as
   a string. Then `manual=True` with a useful `key` (the expected answer, in LaTeX). Ask the teacher if unsure.
8. **Notes for the student.** One short sentence about what is wrong, in the exam's `language`. The key is shown
   next to it anyway, so don't repeat the answer. Library notes are already translated.
9. **Flags for the reviewer.** Standard codes cover most cases. An exam-specific mistake worth tracking (a sign
   convention, P instead of P⁻¹) gets its own code. Declare it in `config.json` `flags`, with one line saying
   what it means.

## Hard rules

These are the mistakes that matter most. Check each one before you finish.

- **The grader is plain Python, also in Sage kernels.** It is not preparsed:
  - `**`, not `^` (which is XOR);
  - `QQ(1)/3`, not `1/3` (which is 0.333...);
  - `matrix(QQ, [[1, 2], [3, 4]])`, with every Sage name imported or taken from `checks_sage`.
- **Never use the student's names** (`A`, `Delta`, `x`, `QQ` from their namespace) for reference data. Recompute
  everything from `params()` and constants. Read the student's *answers* only through `value` or
  `ctx["ns"].get("e2a_basis")`.
- **Compute keys; never paste numbers** computed elsewhere. `keys(p)` recomputes everything for each student.
- **Never compare floats with `==`**: use `check_number`, `close`, `allclose`.
- **Never raise from a check on a student's bad answer.** Read it with the `as_*` readers (which raise `Format`),
  or catch the error. Anything else becomes an `ERROR` flag, which means a grader bug.
- **`key=` must be a value, a `Latex` string, or a plain function of the keys** (`lambda k: k["rank"]`). For
  non-unique answers, use `example(...)`.
- **One `check()` per `(part, sub)` in `config.json`, in exam order**, with `var` exactly as in the notebook.
  Several checks may read the same variable (one per item of a list, with `check_bool_at`).
- **Keep checks fast** (a few seconds per notebook at most), and deterministic.
- **Don't change the exam notebook or the points** without the teacher's approval. If a question is a trap for
  the grader (an answer that can legitimately be empty, an irrational eigenvalue), report it.

## The loop

1. Write `grader.py`. Start from the editor import line (`api_python`, `api_numpy` or `api_sage`), then
   `params`, `keys`, helpers, and `CHECKS` in exam order. Check that it parses: `python -c "import ast;
   ast.parse(open('grader.py').read())"`.
2. Run `cellmark test`. The solutions must get full marks with no flags, and the blank template must come out
   blank. Fix what fails. Usually that is a format the solutions use that you didn't accept, or a key computed
   differently.
3. Write test students (`tests/make_test_submissions.py`, copying the pattern of the examples): copy the
   solutions notebook, replace answer lines, set a fixed ID per student. Cover:
   - right answers in unusual formats, and different valid answers for non-unique questions;
   - typical mistakes, one or two per exercise, with the partial credit you expect;
   - carry-forward: an early mistake and later answers consistent with it;
   - a wrong typed ID (`ID_MISMATCH`, `PARAMS_MISMATCH`), if there are params;
   - garbage: strings, wrong shapes, a crashing cell, an undefined variable.
4. Write `tests/expected.json`: for each student, `about`, the subparts you expect to differ from full marks
   (`score`, `status`, exact `flags`), and `"others": {"score": 1, "flags": []}`. Expectations come from the
   policy, **not** from running the grader and copying its output.
5. `python tests/make_test_submissions.py && cellmark test`. For each failure, decide whether the grader or the
   expectation is wrong, and say which in your report. `cellmark try tests/submissions/<id>.ipynb` shows what
   the grader saw. `cellmark try --keep` keeps the executed notebook.
6. Repeat until everything passes. Then read your grader once more against the hard rules.

Commands take `--kernel NAME` (or `$CELLMARK_KERNEL`) if the kernel installed is not the one in the config.
Ignore `IPKernelApp` warnings about TCP: they are noise.

## Hand-over

End with a message for the teacher containing:

1. **The policy table**: one row per subpart.

   | Subpart | Accepted (and flagged) | Partial credit | Carry-forward | Notes, flags |
   |---|---|---|---|---|
   | 1b.basis | any basis of ker A; the space itself (FORMAT_ALT); columns of a matrix (FORMAT_ALT) | none | – | count / independence / membership notes |
   | 2d.D | P⁻¹MP for the student's P (2c) | none | own P invalid but D diagonal with the eigenvalues: full (CONSISTENCY) | |

2. **Decisions the teacher should confirm**: every choice the statement didn't settle (partial credit, accepted
   formats, carry-forward, what is manual).
3. **Problems found in the exam**: ambiguous statements, data with bad cases for some Δ, answers that can be
   empty.
4. **The test result**: the last `cellmark test` summary, and anything that still fails, with why.

The teacher signs off on the policy, not on the code. Keep the table honest: if a check is looser or stricter
than the statement suggests, say so.
