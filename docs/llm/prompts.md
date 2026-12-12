# Prompts for LLM-assisted grading

These work with any coding agent that can read files and run commands in your exam folder, such as Claude Code,
Codex or Cursor. If yours can't run commands, run `cellmark test` yourself and paste the output back.

Adapt the paths. Give the agent the exam, the solutions and the config. **Don't give it real student
submissions**: test students are fictional for a reason ([../privacy.md](../privacy.md)).

## Write the grader

> Read `docs/llm/GRADER_AUTHORING.md` in the cellmark repository (at `<path to cellmark>`), then write the
> grader for the exam in this folder: `exam.ipynb`, `exam_solutions.ipynb`, `config.json`. Follow the guide's
> loop: grader, then test students and `tests/expected.json`, then `cellmark test` until it passes. Before
> writing tests, show me the policy table and wait for my answers on anything the statements leave open.

## Review an existing grader

> Read `docs/llm/GRADER_AUTHORING.md`, then review `grader.py` against `exam.ipynb` and `config.json`. List,
> by subpart: correct answers it would reject, wrong answers it would accept, formats it doesn't read,
> missing `params_dependent`, floats compared exactly, and any use of the student's own names for
> reference data. Propose test students that would show each problem. Don't change the grader yet.

## Add a test student

> Add a test student to `tests/make_test_submissions.py` that <gives the eigenvectors as a dict
> {eigenvalue: [vectors]}, with one vector scaled by -2>. Add what it must get to `tests/expected.json`,
> based on the policy, not on the grader's output. Then run it and `cellmark test`, and tell me whether
> the grader or the expectation was wrong if it fails.

## A real submission surprised you

> In this exam, a student answered 3b with the following (name and ID removed): `<paste the answer's repr
> from the site>`. The grader gave <0, FORMAT>. Read `docs/llm/GRADER_AUTHORING.md` and `grader.py`.
> Should this be accepted under the policy? If yes, change the check, add a fictional test student with
> the same kind of answer, and run `cellmark test`.

After fixing the grader, run `cellmark all`: only notebooks affected by the change run again, and reviewed
marks that change get an `AUTO_CHANGED` flag.

## Translate notes

> The exam's language is <Catalan>. Translate every note string in `grader.py` (the arguments of
> `out.note(...)`) into it. Keep them short. Don't change anything else.
