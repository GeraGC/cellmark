"""`cellmark init`: start an exam folder, from your own exam notebook or from a template.

    cellmark init my-exam --notebook exam.ipynb [--solutions exam_solutions.ipynb]   reads the notebook
    cellmark init my-exam --template sage|python                                     a working example to edit

From a notebook it detects the exercises and parts (headings in several languages, or cell tags section:1a), the
answer variables of each part (e1a_rank = None, exercise_1_a = ..., ...), the student ID and name variables and
the kernel, asks what it cannot know (points, title...), and writes config.json, a grader.py with one stub per
subpart (graded by hand until you write its check), and tests/. With --yes it asks nothing and takes the defaults.
"""
import ast
import json
import os
import re
import shutil
import sys
from importlib import resources

import nbformat

from .config import DEFAULTS

# Heading words per language: (language, exercise words, part words)
HEADINGS = [
    ("en", "Exercise|Problem|Question", "Part|Question"),
    ("ca", "Exercici|Problema|Pregunta", "Apartat|Part"),
    ("es", "Ejercicio|Problema|Pregunta", "Apartado|Parte"),
    ("fr", "Exercice|Problème|Question", "Partie|Question"),
    ("de", "Aufgabe|Übung", "Teil"),
    ("it", "Esercizio|Problema", "Parte|Punto"),
    ("pt", "Exercício|Problema|Questão", "Alínea|Parte|Item"),
]
EX_TMPL = r"^\s*(?:#+\s*|\*\*\s*)(?:{words})\s+(\d+)"
PART_TMPL = r"^\s*(?:#+\s*|\*\*\s*)(?:{words})\s*\(?\s*([a-z])\s*\)"
SKIP_TMPL = r"^\s*(?:\*\*)?(?:Answer|Resposta|Respuesta|Réponse|Antwort|Risposta|To answer|Per respondre)\b"
ID_NAMES = re.compile(r"(STUDENT_?ID|^ID$|NIU|STUDENT_?NUMBER|MATRIC|DNI|NIA|CODE)", re.I)
LAST_NAMES = re.compile(r"(SURNAME|LAST_?NAME|COGNOM|APELLIDO|NACHNAME|COGNOME|SOBRENOME)", re.I)
FIRST_NAMES = re.compile(r"^(NAME|FIRST_?NAME|GIVEN_?NAME|NOM|NOMBRE|VORNAME|PRENOM|PRÉNOM)$", re.I)


# ------------------------------------------------------------------ detection
def _assigned(src):
    """Names assigned at the top level of a cell (never executed)."""
    names = []
    try:
        tree = ast.parse(src)
    except SyntaxError:  # Sage syntax: fall back to simple line matching
        return [m.group(1) for m in re.finditer(r"^([A-Za-z_]\w*)\s*=(?!=)", src, re.M)]
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else \
            [node.target] if isinstance(node, (ast.AnnAssign, ast.AugAssign)) else []
        for t in targets:
            if isinstance(t, ast.Name):
                names.append(t.id)
    return names


def _sections(nb, ex_rx, part_rx):
    """[(section, cell)] as cellmark's Sections does, with the given patterns."""
    ex, part, out = None, None, []
    for cell in nb.cells:
        tags = [t[8:] for t in cell.get("metadata", {}).get("tags", []) if t.startswith("section:")]
        if tags:
            m = re.match(r"^(\d+)([a-z]?)$", tags[0].strip(), re.I)
            if m:
                ex, part = m.group(1), (m.group(2).lower() or None)
        elif cell.cell_type == "markdown":
            m = ex_rx.search(cell.source)
            if m:
                ex, part = m.group(1), None
            else:
                m = part_rx.search(cell.source)
                if m and ex:
                    part = m.group(1).lower()
        out.append(("header" if ex is None else ex + (part or ""), cell))
    return out


def detect_structure(nb):
    """The heading language that finds the most parts: (language, exercise_pattern, part_pattern, parts)."""
    best = None
    for lang, ex_words, part_words in HEADINGS:
        ex_p, part_p = EX_TMPL.format(words=ex_words), PART_TMPL.format(words=part_words)
        secs = _sections(nb, re.compile(ex_p, re.I | re.M), re.compile(part_p, re.I | re.M))
        parts = []
        for sec, _ in secs:
            if sec != "header" and sec not in parts:
                parts.append(sec)
        score = (sum(1 for p in parts if p[-1].isalpha()), len(parts))
        if best is None or score > best[0]:
            best = (score, lang, ex_p, part_p, secs)
    _, lang, ex_p, part_p, secs = best
    return lang, ex_p, part_p, secs


def _split(part):
    i = len(part.rstrip("abcdefghijklmnopqrstuvwxyz"))
    return part[:i], part[i:]


def detect_answers(secs):
    """{part: [(variable, subpart name)]} and the answer_prefix template.

    An answer variable of part 1a is assigned in that part's code cells and named after the part, with a word
    before it: e1a_rank, ex1a_rank, e1_a_rank, exercise_1_a, exercici_1_a_matrix... The subpart is what follows
    (rank, matrix), or "answer" when nothing does. The prefix template comes from the first variable found."""
    assigned = {}
    for sec, cell in secs:
        if cell.cell_type == "code" and sec != "header":
            for n in _assigned(cell.source):
                if n not in assigned.setdefault(sec, []):
                    assigned[sec].append(n)
    answers, template = {}, None
    lettered = any(_split(sec)[1] for sec in assigned)
    for sec, names in assigned.items():
        ex, letter = _split(sec)
        if lettered and not letter:  # data of a whole exercise (A3 = ..., b1 = ...), not answers
            continue
        rx = re.compile(r"^(?P<head>[A-Za-z]+_?)%s(?P<sep>_?)%s(?P<rest>_\w+)?$"
                        % (re.escape(ex), re.escape(letter)), re.I)
        found = []
        for n in names:
            m = rx.match(n)
            if not m:
                continue
            found.append((n, m.group("rest")[1:] if m.group("rest") else "answer"))
            if template is None:
                core = "{ex}" + m.group("sep") + "{letter}" if (letter and m.group("sep")) else "{part}"
                template = m.group("head") + core + ("_" if m.group("rest") else "")
        if found:
            answers[sec] = found
    return answers, template or DEFAULTS["structure"]["answer_prefix"]


def detect_students(secs):
    """(id_var, {"first_name": var, "last_name": var}) from the cells before the first exercise."""
    names = [n for sec, c in secs if sec == "header" and c.cell_type == "code" for n in _assigned(c.source)]
    id_var = next((n for n in names if ID_NAMES.search(n)), None)
    last = next((n for n in names if LAST_NAMES.search(n)), None)
    first = next((n for n in names if FIRST_NAMES.match(n) and n != last), None)
    nv = {}
    if first:
        nv["first_name"] = first
    if last:
        nv["last_name"] = last
    return id_var, nv


def detect_libs(nb, kernel_language):
    src = "\n".join(c.source for c in nb.cells if c.cell_type == "code")
    if kernel_language == "sage":
        return ["sage"]
    return ["numpy"] if re.search(r"^\s*(import numpy|from numpy)", src, re.M) else []


def available_kernels():
    try:
        from jupyter_client.kernelspec import KernelSpecManager
        specs = KernelSpecManager().get_all_specs()
    except Exception:  # noqa: BLE001
        return []
    return [{"name": n, "display_name": s["spec"].get("display_name", n), "language": s["spec"].get("language", "")}
            for n, s in sorted(specs.items())]


def statement_lines(secs):
    """{section: first line of its markdown}, for comments in the grader skeleton."""
    out = {}
    for sec, c in secs:
        if c.cell_type == "markdown" and sec not in out and sec != "header":
            line = next((ln.strip() for ln in c.source.splitlines() if ln.strip()), "")
            out[sec] = re.sub(r"[*#]+", "", line).strip()[:100]
    return out


# ------------------------------------------------------------------ asking
class Asker:
    def __init__(self, yes=False, inp=input, out=print):
        self.yes, self.inp, self.out = yes, inp, out

    def ask(self, question, default=None, cast=str, choices=None):
        if self.yes:
            return default
        hint = f" [{default}]" if default not in (None, "") else ""
        if choices:
            hint = f" ({'/'.join(str(c) for c in choices)})" + hint
        while True:
            ans = self.inp(f"  {question}{hint}: ").strip()
            if not ans:
                return default
            try:
                val = cast(ans)
            except ValueError:
                self.out("    not valid, try again")
                continue
            if choices and val not in choices:
                self.out(f"    choose one of: {', '.join(str(c) for c in choices)}")
                continue
            return val


def _num(s):
    return float(str(s).replace(",", "."))


def _yes_no(s):
    s = s.strip().lower()
    if s in ("y", "yes", "s", "si", "sí", "1", "true"):
        return True
    if s in ("n", "no", "0", "false"):
        return False
    raise ValueError(s)


# ------------------------------------------------------------------ writing
def grader_skeleton(parts, libs, statements, prefix):
    api = "api_sage" if "sage" in libs else ("api_numpy" if "numpy" in libs else "api_python")
    lines = [
        '"""Grader: one check per subpart. Generated by `cellmark init`; every check starts as manual (graded by hand',
        "in the grading mode) until you write it.",
        "",
        "Replace `manual=True` by `fn=...` (and give key=...) subpart by subpart. A check function is",
        "fn(value, keys, ctx, out) -> score in [0, 1]; libraries: checks_py (always), checks_numpy, checks_sage.",
        "Examples: examples/*/grader.py. LLM assistance is recommended: see docs/llm/ in the cellmark repository.",
        "Then `cellmark test` and `cellmark try`. This file runs in the student's kernel as plain Python.",
        '"""',
        'if "__cellmark_injected__" not in globals():',
        f"    from cellmark.graderlib.{api} import *  # noqa: F403",
        "",
        "",
        "def params(student_id):",
        '    """Personalised data (optional): e.g. {"delta": int(str(student_id)[-1])}. Delete if not needed."""',
        "    return {}",
        "",
        "",
        "def keys(p):",
        '    """Reference data for one student, computed from params (never paste answers by hand)."""',
        "    return {}",
        "",
        "",
        "CHECKS = [",
    ]
    for part, subs in parts.items():
        lines.append(f"    # {part}: {statements.get(part, '')}".rstrip())
        for var, sub in subs:
            lines.append(f"    check({part!r}, {sub!r}, {var!r}, manual=True),  # TODO")
    lines.append("]")
    return "\n".join(lines) + "\n"


def _write(path, text, force, log):
    if os.path.exists(path) and not force:
        log(f"  [keep] {path} exists (use --force to overwrite)")
        return False
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    log(f"  wrote {path}")
    return True


GITIGNORE = """# cellmark: student data and generated files. Never commit them.
input/
work/
review/
site/
output/
*.bak
__pycache__/
"""


def _write_gitignore(folder, log):
    _write(os.path.join(folder, ".gitignore"), GITIGNORE, False, log)


def from_template(folder, kind, force=False, log=print):
    src = resources.files(__package__).joinpath("templates", kind)
    if not src.is_dir():
        raise SystemExit(f"no template {kind!r} (sage, python)")
    if os.path.exists(folder) and os.listdir(folder) and not force:
        raise SystemExit(f"{folder} is not empty (use --force to write into it)")
    # an installed package may hold compiled files next to the template's grader.py
    shutil.copytree(str(src), folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    cfg_path = os.path.join(folder, "config.json")
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["exam_id"] = os.path.basename(os.path.abspath(folder))
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    _write_gitignore(folder, lambda *a: None)
    log(f"  {kind} template copied to {folder}: edit exam.ipynb, exam_solutions.ipynb, grader.py, config.json;"
        f" then `cellmark test`")


def from_notebook(folder, notebook, solutions=None, yes=False, force=False, inp=input, log=print, title=None,
                  kernel=None):
    folder = os.path.abspath(folder)
    os.makedirs(folder, exist_ok=True)
    nb = nbformat.read(notebook, as_version=4)
    A = Asker(yes, inp, log)
    lang, ex_p, part_p, secs = detect_structure(nb)
    answers, prefix = detect_answers(secs)
    id_var, name_vars = detect_students(secs)
    statements = statement_lines(secs)
    n_sub = sum(len(v) for v in answers.values())
    log(f"  {os.path.basename(notebook)}: headings in {lang!r}, {len(answers)} part(s) with answer variables, "
        f"{n_sub} subpart(s); answer variables look like {prefix!r}")
    for part, subs in answers.items():
        log(f"    {part}: " + ", ".join(v for v, _ in subs))
    if not answers:
        log("  [warn] no answer variables found. Each part needs headings like '## Exercise 1' and '**Part (a):**'"
            " (or cell tags section:1a), and answers assigned to variables such as e1a_name = None.")
    if not id_var:
        log("  [warn] no student ID variable found before the first exercise (e.g. STUDENT_ID = \"\")")
    ks = nb.metadata.get("kernelspec") or {}
    known = available_kernels()
    kname = kernel or ks.get("name")
    if not yes and known:
        log("  kernels here: " + ", ".join(f"{k['name']} ({k['language']})" for k in known))
    kname = A.ask("Jupyter kernel", kname or (known[0]["name"] if known else "python3"))
    kinfo = next((k for k in known if k["name"] == kname), None)
    klang = (kinfo or {}).get("language") or ks.get("language") or ("sage" if "sage" in kname else "python")
    kdisplay = (kinfo or {}).get("display_name") or ks.get("display_name") or kname
    title = title or A.ask("Exam title", os.path.basename(folder))
    language = A.ask("Language of reports and messages", lang if lang in ("en", "ca") else "en", choices=["en", "ca"])
    id_var = A.ask("Variable with the student ID", id_var or "STUDENT_ID")
    sol_id = None
    if solutions:
        from .intake import notebook_vars
        sol_id = notebook_vars(solutions, [id_var]).get(id_var)
    guess = (r"^[0-9]{%d}$" % len(sol_id)) if sol_id and sol_id.isdigit() else r"^[A-Za-z0-9_.-]+$"
    id_pattern = A.ask("Student IDs look like (regular expression)", guess)
    n = len(sol_id) if sol_id else 7
    blank_id = next((c for c in ("0" * n, "9" * n, "blank", "0")
                     if re.fullmatch(id_pattern, c) and c != sol_id), None)
    mode = A.ask("Submissions come from", "plain", choices=["plain", "moodle"])
    total = A.ask("Total points", 10.0, cast=_num)
    parts = {}
    per_part = round(total / max(len(answers), 1), 4)
    split = A.ask(f"Points per part: equal ({per_part:g} each), or ask for each", "equal",
                  choices=["equal", "ask"]) if answers else "equal"
    for part, subs in answers.items():
        pts = per_part if split == "equal" else A.ask(f"  points of {part}", per_part, cast=_num)
        parts[part] = {"points": pts, "subparts": {sub: sub.replace("_", " ") for _, sub in subs}}
    cf = A.ask("Credit for answers right only from the student's own earlier answers (carry-forward), 0 to 1",
               1.0, cast=_num)
    libs = detect_libs(nb, klang)
    nb_rel = os.path.relpath(os.path.abspath(notebook), folder)
    if nb_rel.startswith(".."):
        shutil.copy2(notebook, os.path.join(folder, "exam.ipynb"))
        nb_rel = "exam.ipynb"
    sol_rel = "exam_solutions.ipynb"
    if solutions:
        sol_rel = os.path.relpath(os.path.abspath(solutions), folder)
        if sol_rel.startswith(".."):
            shutil.copy2(solutions, os.path.join(folder, "exam_solutions.ipynb"))
            sol_rel = "exam_solutions.ipynb"
    cfg = {
        "_help": "Every key but \"parts\" has a default: see docs/configuration.md. Edit it here or in the site's "
                 "config.html. Paths are relative to this file.",
        "exam_id": os.path.basename(folder), "title": title, "language": language, "template": nb_rel,
        "kernel": {"name": kname, "display_name": kdisplay, "language": klang},
        "students": {"id_var": id_var, "name_vars": name_vars, "id_pattern": id_pattern},
        "intake": {"mode": mode},
        "structure": {"exercise_pattern": ex_p, "part_pattern": part_p,
                      "statement_skip_pattern": SKIP_TMPL, "answer_prefix": prefix},
        "grader": {"file": "grader.py", "libs": libs},
        "marking": {"carry_forward_fraction": cf, "pass_mark": round(total / 2, 4)},
        "test": {"solutions": sol_rel, "blank_id": blank_id, "submissions": "tests/submissions",
                 "expected": "tests/expected.json"},
        "parts": parts,
    }
    if mode == "moodle":
        cfg["intake"]["moodle_fullname"] = A.ask("How Moodle writes full names", "{first_name} {last_name}")
        cfg["class_list"] = {"file": A.ask("Class list file (.csv, .ods, .xlsx)", "input/class_list.csv"),
                             "columns": DEFAULTS["class_list"]["columns"]}
    _write(os.path.join(folder, "config.json"), json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", force, log)
    _write(os.path.join(folder, "grader.py"), grader_skeleton(answers, libs, statements, prefix), force, log)
    _write(os.path.join(folder, "tests", "expected.json"),
           '{\n  "_comment": "One entry per notebook in tests/submissions/<id>.ipynb: see cellmark/testing.py."\n}\n',
           False, log)
    os.makedirs(os.path.join(folder, "tests", "submissions"), exist_ok=True)
    _write_gitignore(folder, log)
    log("  next: write the checks in grader.py (docs/llm/ has a guide for doing it with an LLM), put a solved copy "
        f"in {sol_rel}, set test.solutions_id or a valid {id_var} in it, then `cellmark test`")
    return cfg


def main(args, log=print):
    if args.template:
        return from_template(args.folder, args.template, force=args.force, log=log)
    if not args.notebook:
        if args.yes or not sys.stdin.isatty():
            raise SystemExit("give --notebook EXAM.ipynb (your exam) or --template sage|python")
        kind = Asker().ask("No notebook given: start from a template", "python", choices=["python", "sage"])
        return from_template(args.folder, kind, force=args.force, log=log)
    return from_notebook(args.folder, args.notebook, solutions=args.solutions, yes=args.yes, force=args.force,
                         log=log, title=args.title, kernel=args.kernel)
