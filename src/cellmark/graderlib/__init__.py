"""The code that runs inside the student's kernel.

``grader_cell_source`` builds the injected cell: the runtime, the check libraries and the exam's grader are
embedded as strings and executed with ``exec`` in a fresh namespace, so they are plain Python (never preparsed
by Sage) and never clash with the student's names. The student's namespace is passed in explicitly.

Importing this package does not import the libraries (checks_sage needs Sage, checks_numpy needs numpy).
"""
from importlib import resources

LIBS = {
    "python": ["runtime.py", "checks_py.py"],  # always included, first
    "numpy": ["checks_numpy.py"],
    "sage": ["checks_sage.py"],
}

ENTRY = '''# cellmark grader: injected automatically, do not edit.
# The sources below run with exec(), as plain Python, in a namespace of their own.
def _cellmark_entry(_ns, _sources, _student_id, _settings):
    _g = {"__name__": "cellmark_grader", "__cellmark_injected__": True}
    for _name, _src in _sources:
        exec(compile(_src, "<cellmark:" + _name + ">", "exec"), _g)
    _g["emit"](_g["cellmark_main"](_ns, _student_id, _settings, _g))


_cellmark_entry(globals(), @SOURCES@, @STUDENT_ID@, @SETTINGS@)
del _cellmark_entry
'''


def lib_source(name):
    return resources.files(__package__).joinpath(name).read_text(encoding="utf-8")


def sources(libs, grader_name, grader_src):
    """[(file name, source)] in execution order."""
    names = list(LIBS["python"])
    for lib in libs:
        if lib not in LIBS:
            raise ValueError(f"unknown grader lib {lib!r} (known: {', '.join(LIBS)})")
        if lib != "python":
            names += [n for n in LIBS[lib] if n not in names]
    return [(n, lib_source(n)) for n in names] + [(grader_name, grader_src)]


def grader_cell_source(libs, grader_name, grader_src, student_id, settings):
    return (ENTRY.replace("@SOURCES@", repr(sources(libs, grader_name, grader_src)))
            .replace("@STUDENT_ID@", repr(str(student_id))).replace("@SETTINGS@", repr(settings)))


def exec_grader(libs, grader_name, grader_src):
    """Run the sources in a fresh namespace in this Python (no kernel): for tests and quick checks.
    Needs the libraries' dependencies (numpy, Sage) to be importable here."""
    g = {"__name__": "cellmark_grader", "__cellmark_injected__": True}
    for name, src in sources(libs, grader_name, grader_src):
        exec(compile(src, f"<cellmark:{name}>", "exec"), g)
    return g
