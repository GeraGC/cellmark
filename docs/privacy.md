# Student data: what is where

cellmark runs on your computer and sends nothing anywhere. The site includes its own copy of MathJax to render
maths, so it works offline. A student report opened on its own, outside the site, loads MathJax from a CDN instead. Its folders do contain personal data, so it matters where you keep them and with whom
you share them.

| Folder or file | Contains | Share with |
|---|---|---|
| `input/submissions/`, `work/` | Submissions, executed notebooks, results, the roster (names, IDs, original file names). | Nobody. Regenerable from the raw submissions. |
| `review/review.json`, `review.log.jsonl` | Every reviewer's marks and comments, with reviewer names and times. | Reviewers, if they run cellmark. Keep a backup: it is the only thing that can't be regenerated. |
| `site/` | Names, IDs, grades, flags, code and outputs of every student. | Reviewers only, through something with access control (a shared drive with permissions, not a public link). |
| `site/reports/`, `output/feedback.zip` | One report per student: their own marks, answers, keys and comments. No flags. | Each student gets only their own. |
| `output/grades.csv`, `summary.csv`, `review.csv` | Grades, names, IDs, flags. | Your gradebook. |
| the class list | Names and IDs of every student. | Nobody. |

Some precautions:

- **Never commit exam folders to a public repository.** The `.gitignore` of this repository and of new exam
  folders excludes `input/`, `work/`, `review/`, `site/` and `output/`. Check before you push anything.
- **Generated files can live elsewhere**: `cellmark all --out ~/private/exam1` keeps them out of a synced or
  shared folder.
- **`cellmark serve`** listens on `127.0.0.1` (this computer only) by default, and saving needs the token in the
  URL it prints. `--host 0.0.0.0` makes it reachable from the network: anyone who has the URL and the token can
  then change marks. Use it only on a network you trust.
- **Student code runs on your computer** when cellmark executes the notebooks, with your user's permissions. It
  is the same as opening and running a student's notebook in Jupyter. If that is a concern, run cellmark in a
  container or a separate user account.
- **The grading mode without a server** keeps unexported edits in the browser's local storage, on that computer.
  Export them, and clear the site data on shared computers.
- **Flags and reviewer notes** are never in student reports. Comments written in the grading mode *are*:
  they are written for the student.
- **Try in Sagebrush** (experimental, off by default): the links contain the student's code and ID, but not
  their name. Opening one loads that code into a third-party web page, which keeps its notebooks in that
  browser's storage (and syncs them if you are signed in there). Don't sign in, share or publish from it, and
  delete the notebook afterwards on shared computers. The code runs in the browser, and the part of the link
  holding it is not sent to the server.
- **LLM assistance**: when an LLM helps write a grader, give it the exam, the solutions and fictional test
  students, not real submissions. If you want its help with a real submission that confused the grader,
  remove the name and ID first, and check your institution's rules.
