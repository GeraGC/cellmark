"""Loading and validating an exam's config.json.

Paths in the config are relative to the folder holding config.json (the exam folder). Generated files
(work/, review/, site/, output/) go under the output root, which is the exam folder unless --out is given.
"""
import copy
import json
import os
import re
from dataclasses import dataclass

DEFAULTS = {
    "exam_id": None,
    "title": "",
    "language": "en",
    "template": "exam.ipynb",
    "kernel": {"name": "python3", "display_name": "Python 3", "language": "python"},
    "students": {
        "id_var": "STUDENT_ID",
        "name_vars": {"first_name": "NAME", "last_name": "SURNAME"},
        "id_pattern": r"^[A-Za-z0-9_.-]+$",
    },
    "intake": {
        "mode": "plain",
        "filename_pattern": r"^(?P<id>[A-Za-z0-9_.-]+)\.ipynb$",
        "moodle_fullname": "{first_name} {last_name}",
    },
    "class_list": {
        "file": None,
        "columns": {"id": "ID number", "first_name": "First name", "last_name": "Last name"},
    },
    "structure": {
        "exercise_pattern": r"^\s*(?:#+\s*|\*\*\s*)Exercise\s+(\d+)",
        "part_pattern": r"^\s*(?:#+\s*|\*\*\s*)Part\s*\(?\s*([a-z])\s*\)",
        "statement_skip_pattern": r"^\s*(?:\*\*)?(?:Answer|To answer)\b",
        "answer_prefix": "e{part}_",
        "data_calls": ["vector", "matrix", "int", "float", "Integer", "QQ", "ZZ", "str", "list", "tuple", "var",
                       "range", "np.array", "numpy.array", "array"],
    },
    "grader": {"file": "grader.py", "libs": None},
    "run": {"cell_timeout": 60, "parallel_kernels": 4},
    "marking": {"carry_forward_fraction": 1.0, "pass_mark": None},
    "flags": {},
    "site": {"jupyter_url": None, "jupyter_root": ".", "sagebrush": False, "sagebrush_url": "https://sagebrush.space/"},
    "test": {
        "solutions": "exam_solutions.ipynb",
        "submissions": "tests/submissions",
        "expected": "tests/expected.json",
        "solutions_id": None,
        "blank_id": None,
    },
    "paths": {
        "submissions_raw": "input/submissions",
        "submissions": "work/submissions",
        "executed": "work/executed",
        "results": "work/results",
        "roster": "work/roster.csv",
        "review": "review/review.json",
        "site": "site",
        "output": "output",
    },
    "parts": {},
}

# Paths relative to the exam folder (inputs); the others are relative to the output root.
INPUT_PATHS = ("submissions_raw",)


class ConfigError(Exception):
    pass


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k != "parts" and k != "flags":
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


@dataclass
class Subpart:
    part: str
    sub: str
    label: str
    points: float
    manual: bool

    @property
    def key(self):
        return f"{self.part}.{self.sub}"


class Config(dict):
    """The merged config (a dict), plus where it lives."""

    def __init__(self, data, path):
        super().__init__(data)
        self.path = os.path.abspath(path)
        self.root = os.path.dirname(self.path)

    # ------------------------------------------------------------ paths
    def input_path(self, rel):
        return None if rel is None else os.path.normpath(os.path.join(self.root, rel))

    @property
    def template_path(self):
        return self.input_path(self["template"])

    @property
    def grader_path(self):
        return self.input_path(self["grader"]["file"])

    @property
    def grader_libs(self):
        libs = self["grader"].get("libs")
        if libs is None:
            libs = ["sage"] if self["kernel"].get("language") == "sage" else []
        return [lib for lib in libs if lib != "python"]

    # ------------------------------------------------------------ parts
    def subparts(self, part):
        """[Subpart] of a part; points split by weight (default 1 each)."""
        pc = self["parts"][part]
        items = []
        for sub, v in (pc.get("subparts") or {"_": part}).items():
            if isinstance(v, str):
                items.append((sub, v, 1.0, bool(pc.get("manual"))))
            else:
                items.append((sub, v.get("label", sub), float(v.get("weight", 1)),
                              bool(v.get("manual", pc.get("manual")))))
        tot = sum(w for _, _, w, _ in items) or 1.0
        return [Subpart(part, sub, label, float(pc["points"]) * w / tot, man) for sub, label, w, man in items]

    def all_subparts(self):
        return [s for p in self["parts"] for s in self.subparts(p)]

    @property
    def max_total(self):
        return sum(float(p["points"]) for p in self["parts"].values())

    @property
    def pass_mark(self):
        pm = self["marking"].get("pass_mark")
        return self.max_total / 2 if pm is None else float(pm)


class Paths:
    """Where generated files go: under --out (default: the exam folder), with the layout of config "paths"."""

    def __init__(self, cfg, out=None, submissions=None):
        p = cfg["paths"]
        self.root = os.path.abspath(out) if out else cfg.root

        def gen(key):
            return os.path.normpath(os.path.join(self.root, p[key]))
        self.submissions_raw = cfg.input_path(p["submissions_raw"])
        self.submissions = os.path.abspath(submissions) if submissions else gen("submissions")
        self.executed = gen("executed")
        self.results = gen("results")
        self.roster = gen("roster")
        self.review = gen("review")
        self.site = gen("site")
        self.output = gen("output")
        self.marks = os.path.join(os.path.dirname(self.results), "marks.json")

    def ensure(self):
        for d in (self.executed, self.results, self.output, os.path.dirname(self.review)):
            os.makedirs(d, exist_ok=True)


def find_config(path=None):
    if path:
        path = os.path.abspath(path)
        if os.path.isdir(path):
            path = os.path.join(path, "config.json")
        if not os.path.exists(path):
            raise ConfigError(f"config not found: {path}")
        return path
    d = os.getcwd()
    while True:
        cand = os.path.join(d, "config.json")
        if os.path.exists(cand):
            return cand
        parent = os.path.dirname(d)
        if parent == d:
            raise ConfigError("no config.json here or in any parent folder (use --config)")
        d = parent


def load_config(path=None):
    path = find_config(path)
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except json.JSONDecodeError as e:
        raise ConfigError(f"{path}: invalid JSON: {e}") from None
    raw.pop("$schema", None)
    cfg = Config(_merge(DEFAULTS, raw), path)
    problems = validate(cfg)
    if problems:
        raise ConfigError(f"{path}:\n  " + "\n  ".join(problems))
    if not cfg.get("exam_id"):
        cfg["exam_id"] = os.path.basename(cfg.root)
    return cfg


def validate(cfg):
    """A list of problems (empty if the config is usable)."""
    problems = []
    parts = cfg.get("parts")
    if not isinstance(parts, dict) or not parts:
        problems.append('"parts" must be a non-empty object: {"1a": {"points": 1}, ...}')
        return problems
    for part, pc in parts.items():
        if not isinstance(pc, dict) or not isinstance(pc.get("points"), (int, float)) or pc["points"] < 0:
            problems.append(f'part {part!r}: needs "points" (a number >= 0)')
            continue
        subs = pc.get("subparts")
        if subs is not None:
            if not isinstance(subs, dict) or not subs:
                problems.append(f'part {part!r}: "subparts" must be a non-empty object')
                continue
            for sub, v in subs.items():
                if "." in sub:
                    problems.append(f"part {part!r}: subpart name {sub!r} must not contain '.'")
                if not isinstance(v, (str, dict)):
                    problems.append(f'part {part!r}, subpart {sub!r}: a label, or {{"label": ..., "weight": ...}}')
                elif isinstance(v, dict) and not isinstance(v.get("weight", 1), (int, float)):
                    problems.append(f"part {part!r}, subpart {sub!r}: weight must be a number")
    for where, key in (("structure", "exercise_pattern"), ("structure", "part_pattern"),
                       ("structure", "statement_skip_pattern"), ("students", "id_pattern"),
                       ("intake", "filename_pattern")):
        try:
            re.compile(cfg[where][key] or "")
        except re.error as e:
            problems.append(f"{where}.{key}: invalid regular expression: {e}")
    if "(?P<id>" not in cfg["intake"]["filename_pattern"]:
        problems.append("intake.filename_pattern needs a named group (?P<id>...)")
    if cfg["intake"]["mode"] not in ("plain", "moodle"):
        problems.append('intake.mode must be "plain" or "moodle"')
    cf = cfg["marking"].get("carry_forward_fraction")
    if not isinstance(cf, (int, float)) or not 0 <= cf <= 1:
        problems.append("marking.carry_forward_fraction must be between 0 and 1")
    for lib in cfg["grader"].get("libs") or []:
        if lib not in ("python", "numpy", "sage"):
            problems.append(f"grader.libs: unknown library {lib!r} (python, numpy, sage)")
    return problems
