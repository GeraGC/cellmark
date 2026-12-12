# Exam templates

Each folder is a complete, minimal exam, which passes `cellmark test` as it is. Start one with:

```sh
cellmark init ~/exams/midterm --template sage      # or --template python
```

or, better, start from your own exam notebook: `cellmark init ~/exams/midterm --notebook exam.ipynb`.

| File | What to do with it |
|---|---|
| `exam.ipynb` | The notebook students get. Keep the conventions: the header cell (`NAME`, `SURNAME`, `STUDENT_ID`); headings `## Exercise N` and `**Part (x):**` (or cell tags `section:1a`); a code cell, then an answer cell assigning `e<part>_<name> = None` between the `####` lines. |
| `exam_solutions.ipynb` | A copy of `exam.ipynb`, solved, with a valid `STUDENT_ID`. `cellmark test` checks it gets full marks. |
| `grader.py` | One `check(...)` per subpart. Writing it by hand works; LLM assistance is recommended (guide in `docs/llm/`). |
| `config.json` | Points per part and subpart, kernel, student ID pattern, intake mode. Also editable in the site's `config.html`. |
| `tests/` | Notebooks that exercise the grader (unusual formats, typical mistakes, carry-forward), and what each must get. |

The exercise in the templates only illustrates the format: replace it with yours. Complete exams are in the
repository's `examples/`.
