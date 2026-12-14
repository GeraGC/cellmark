# Getting submissions in and grades out (Moodle and others)

cellmark doesn't talk to any learning platform. It reads a folder of notebooks and writes files that a platform
can import. Moodle's assignment module is supported directly. Other platforms work through plain mode and the
CSV files.

## In: intake

`cellmark intake` (the first step of `cellmark all`) reads the raw submissions in `input/submissions/`, which it
never modifies. It writes one notebook per student, `work/submissions/<id>.ipynb`, and a roster,
`work/roster.csv`, which records how each file was matched. Problems are listed at the end: files it can't
match, IDs claimed by several files, students in the class list with no submission.

To skip intake, use `cellmark all --dir FOLDER`, where `FOLDER` holds notebooks already named `<id>.ipynb`.

### Plain mode

```json
"intake": {"mode": "plain", "filename_pattern": "^(?P<id>[0-9]{6})\\.ipynb$"}
```

The student ID comes from the file name, through the `id` group of `filename_pattern`. If the name doesn't
match, cellmark looks for an ID among the name's parts (`exam_123456_final.ipynb`), and then for the ID typed in
the notebook. A class list is optional: with one, names come from it, and IDs not in it are reported.

### Moodle mode

Moodle's *Download all submissions* gives a zip of files named
`<Full Name>_<participant id>_assignsubmission_file_<student's file name>`. Unzip it into `input/submissions/`
and set:

```json
"intake": {"mode": "moodle", "moodle_fullname": "{first_name} {last_name}"},
"class_list": {"file": "classlist.csv",
               "columns": {"id": "ID number", "first_name": "First name", "last_name": "Last name"}}
```

- **The class list** is Moodle's participants export, or any CSV, ODS or XLSX file with a header row. Map its
  column headers in `class_list.columns`.
- **Matching**: each file is matched to a student by the full name Moodle wrote. `moodle_fullname` says how Moodle
  writes it, e.g. `"{last_name}, {first_name}"` on some sites. If no name matches, an ID in the student's own
  file name is used. Accents, case and spacing don't matter.
- **The ID typed in the notebook** is only compared, never trusted to identify the file. A difference is flagged
  `ID_MISMATCH`.

The original file name is kept in the roster, for the feedback files.

## Out: grades and feedback

`cellmark report` (the last step of `cellmark all`) writes `output/`:

| File | Contents | Use |
|---|---|---|
| `grades.csv` | `id, grade` | Import into the gradebook (Moodle: *Grades → Import → CSV*, matching on the ID number). |
| `summary.csv` | id, names, original file, points per part, total, flags | For your own records or a spreadsheet. |
| `review.csv` | one row per student and subpart | Read-only view of the marks and the review. |
| `feedback.zip` | one HTML report per student | Moodle: *Upload multiple feedback files in a zip*. |

The reports in `feedback.zip` are named after each student's original submission file, with `.html` instead of
`.ipynb`: `Ann Smith_4321_assignsubmission_file_exam.html`. That is what Moodle's feedback upload uses to match
them, so point intake at the files exactly as Moodle gave them, not at renamed copies. Plain mode names them after
the input file too. With `--dir` (no intake) they are named `<id>.html`; send them however you like.

Grades are provisional while manual subparts are pending. The overview marks those students, and the statistics
count them.

## Other platforms

Most platforms can export submissions as files that carry the student's ID or login in their name. Use plain
mode with a `filename_pattern` that captures it, and import `grades.csv` back with the platform's CSV import.
If the platform names files differently, rename them into `<id>.ipynb` with a short script and use `--dir`.
