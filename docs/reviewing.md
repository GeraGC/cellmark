# Reviewing: the site and the grading mode

`cellmark all` (and `cellmark report`) builds a site in `site/` for the people who grade. It works opened directly
from disk or a shared drive, or served by `cellmark serve`.

| Page | What it shows |
|---|---|
| `index.html` | Every student: total, one coloured cell per part, flags not yet reviewed. Filter, sort, and search by name or ID. |
| `student.html?id=<id>` | One student: marks per subpart, the answer next to the key, notes, flags. It also has the code of each part, highlighted (the student's own lines stand out from the template's), and the full notebook with outputs. |
| `grade.html` | The grading mode (below). |
| `stats.html` | Mark distribution; outcomes and averages per part and per exercise; marks by parameter (Δ), to check that no version of the exam was harder. |
| `config.html` | The config editor ([configuration.md](configuration.md)). |
| `reports/` | One report per student, for the students: marks, answers, keys, notes and comments. No flags. |
| `notebooks/` | Each submission, as submitted and as executed (without the grader cell), to download and open in Jupyter. |

Student HTML outputs are never inserted as HTML: they are shown as maths, images or text, so a student's notebook
can't run scripts in a reviewer's browser.

## The grading mode

`grade.html` goes through the items that need a human, one at a time:

- **By question**: one subpart, every student. This is the fastest way to be consistent.
- **By student**: every subpart of one student.

The queue shows first what needs attention: flags not yet reviewed, and manual subparts. Each item shows the
answer, the key (and the student's own key, for carry-forward), the notes, the flags, and the student's code for
that part. A link opens the full notebook.

For each item you can:

- **set the points** (type them, or `0`, `h` for half, `f` for full), **accept the automatic mark** (`a`), or
  **mark it as reviewed** without changing it (`r`);
- **write a comment for the student** on the part (`c`). Comments already written for that part can be reused
  with a click;
- **apply the same mark to every student with the same answer** *and* the same automatic verdict, at once;
- **undo** (`u`).

`j`/`k` (or the arrow keys) move through the queue, and `e` jumps to the points box. `n`/`p` (or the ‹ ›
buttons next to the list) go to the next or previous question or student that has something in the current
filter. Marks and totals update everywhere in the site as you go.

Reviewed scores are stored as fractions of the subpart's maximum. If you change points in `config.json`, the
review is rescaled with them.

## Experimental: Try in Sagebrush

Reading the code is usually enough, and the full notebook with outputs is a click away. When you want to *run*
a student's code (change a line, print an intermediate value), you can download the notebook and open it in
Jupyter, or, with `"site": {"sagebrush": true}` in `config.json`, use the *Try in Sagebrush* links.

[Sagebrush](https://sagebrush.space) is a notebook that runs Python, and much of Sage, inside the browser. Each
part on the student page and in the grading mode gets a link that opens the student's cells from the start of the
notebook to the end of that part; the student page also has one for the whole notebook. Things to know:

- **Nothing runs until you press *Run all*.** The cells are in the link itself, after the `#`, which browsers do
  not send to the server.
- **The grader cell is not included**, cells that ran out of time are commented out, and the student's name
  variables are replaced by empty strings. The ID stays, because the exam's data usually depends on it.
- **Coverage is partial.** Sagebrush implements a growing part of Sage. In our tests, `rank`, `rref`, `inverse`,
  `right_kernel`, `charpoly`, `eigenvalues`, `eigenvectors_right`, `is_diagonalizable` and `solve_right` worked,
  and `row_space`, `column_space`, `span` and `pseudoinverse` did not yet. A cell that fails there may work in
  Jupyter: never decide a mark on a Sagebrush error. Its own search box tells you whether a function is
  available.
- Python exams open in its Python mode. Most of NumPy works there, but not all of it: in our tests,
  `np.linalg.matrix_rank` of a complex matrix stopped with *complex matrices are not supported by sagebrush's
  numpy.linalg yet*. Other libraries may be missing.

This is off by default; see [privacy.md](privacy.md) before switching it on.

## Saving: two ways

### cellmark serve

```sh
cellmark serve              # --open to open the browser, --port, --host
```

The site is served from this computer (`127.0.0.1`, port 8765). Open the URL it prints, which carries a token:
every edit is saved at once into `review/review.json`, and each change is also appended to
`review/review.log.jsonl` (who, when, before and after). The config editor saves too, and *Rebuild* re-runs
`cellmark report`.

The server only answers on this computer unless you pass `--host`. Anyone who can reach the port *and* has the
token can change marks: don't expose it on a network you don't trust.

### No server

Open `site/index.html` from disk, or from a shared drive. Nothing needs to be installed. Edits are kept in that
browser, and a bar shows how many have not been exported yet. *Export review file* downloads them as a JSON file.

Whoever runs cellmark merges the file:

```sh
cellmark import-review review-alice.json review-bob.json   # --dry-run to preview
```

That merges the edits into `review/review.json` (the previous version is kept as `.bak`) and rebuilds the site.
When the reviewer opens the rebuilt site, the edits already merged drop out of their pending count.

## Several reviewers and conflicts

Each edit carries who made it, when, and which version of the entry the reviewer saw. Merging (by the server, or
by `import-review`) follows the same rules:

| Case | Result |
|---|---|
| Same values as stored | Nothing to do. |
| The stored entry is the version the reviewer saw | Applied. |
| The stored entry was written by the same reviewer earlier | Applied (a newer edit supersedes an older one; an older one is skipped as stale). |
| Someone else changed it in between, to different values | **Conflict**: the stored version is kept, and both versions are reported. |
| Invalid (unknown subpart, score outside [0, 1]) | Skipped and reported. |

`import-review --prefer-incoming` takes the file's version on conflicts instead. Under `cellmark serve`, a
conflict is shown in the page and nothing is overwritten.

## When the grader changes after reviewing

Fix the grader and run `cellmark all` again: only affected notebooks are re-run. Reviewed marks are kept. If the
automatic mark of a reviewed subpart changed, it gets an `AUTO_CHANGED` flag, so you can check that the
review still makes sense.

## For spreadsheet users

`output/review.csv` has one row per student and subpart: maximum, automatic mark and status, reviewed points,
flags, the part's comment and the answer. It is read-only: changes made in it are not imported. Use the grading mode, or `import-review`.
