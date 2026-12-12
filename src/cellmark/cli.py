"""cellmark command line.

  cellmark init DIR         start an exam folder (--notebook EXAM.ipynb, or --template sage|python)
  cellmark all              intake -> prepare -> run -> collect -> report
  cellmark test             grade the solutions, the blank template and the test submissions; compare
  cellmark try NOTEBOOK     grade one notebook and show what the grader saw
  cellmark report           marks (results + review) -> site/ and output/ (grades, summary, feedback.zip)
  cellmark serve            the site with the grading mode saving into review/review.json
  cellmark import-review F  merge review files exported from the grading mode, then report
  cellmark intake | prepare | run | collect     the individual steps

Run it in the exam folder (where config.json is), or pass --config. The Jupyter kernel is the config's
(kernel.name); --kernel or $CELLMARK_KERNEL override it, e.g. when Sage's kernel has another name here.
"""
import argparse
import os
import sys

from . import __version__
from .config import ConfigError, Paths, load_config


def _steps(cfg, paths, args):
    from .export.tables import compute, write_tables
    from .intake import run_intake
    from .pipeline.collect import collect
    from .pipeline.prepare import prepare
    from .pipeline.run import run

    def do_intake():
        return run_intake(cfg, paths)

    def do_prepare():
        prepare(cfg, paths, args.only, args.force)

    def do_run():
        run(cfg, paths, args.only, args.force)

    def do_collect():
        collect(cfg, paths, args.only)

    def do_report():  # always every student (--only limits prepare, run and collect)
        from .site import build_site
        summary = compute(cfg, paths)
        write_tables(cfg, paths, summary)
        build_site(cfg, paths, summary)

    return {"intake": do_intake, "prepare": do_prepare, "run": do_run, "collect": do_collect, "report": do_report}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cellmark", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"cellmark {__version__}")
    sub = ap.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def kernel_opt(p):
        p.add_argument("--kernel", help="Jupyter kernel to use instead of the config's (also: $CELLMARK_KERNEL)")

    def common(p, only=True):
        kernel_opt(p)
        p.add_argument("--config", help="config.json, or the exam folder (default: search from here upwards)")
        p.add_argument("--out", help="root for generated files (default: the exam folder)")
        if only:
            p.add_argument("--only", help="comma-separated student IDs")
            p.add_argument("--force", action="store_true", help="prepare and run again even if up to date")
            p.add_argument("--dir", help="submissions folder, files named <id>.ipynb (skips intake)")
        return p

    for name, hlp in [("all", "intake (unless --dir) -> prepare -> run -> collect -> report"),
                      ("intake", "raw submissions -> <id>.ipynb + roster"),
                      ("prepare", "copy submissions with the grader cell appended"),
                      ("run", "execute the prepared notebooks"),
                      ("collect", "read the grader output into results/"),
                      ("report", "marks -> site/ (overview, students, reports, stats), output/ (CSV, zip)")]:
        common(sub.add_parser(name, help=hlp, description=hlp))
    p = sub.add_parser("serve", help="serve the site; the grading mode saves into review/review.json")
    common(p, only=False)
    p.add_argument("--host", default="127.0.0.1", help="address to listen on (default: this computer only)")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--open", action="store_true", help="open the grading mode in the browser")
    p = sub.add_parser("import-review", help="merge review files exported from the grading mode, then report")
    common(p, only=False)
    p.add_argument("files", nargs="+", metavar="FILE")
    p.add_argument("--prefer-incoming", action="store_true",
                   help="on conflicts, take the file's version instead of keeping the stored one")
    p.add_argument("--dry-run", action="store_true", help="show what would change, save nothing")
    p = sub.add_parser("test", help="check the grader on the solutions, the template and the test submissions")
    p.add_argument("--config")
    p.add_argument("--out", help="where to run (default: work/test in the exam folder)")
    p.add_argument("--force", action="store_true", help="run every test notebook again")
    p.add_argument("-v", "--verbose", action="store_true", help="show every subpart, also when passing")
    kernel_opt(p)
    p = sub.add_parser("try", help="grade one notebook and show what the grader saw")
    p.add_argument("notebook")
    p.add_argument("--config")
    p.add_argument("--id", help="student ID to grade it as (default: the one typed in it, or its file name)")
    p.add_argument("--keep", action="store_true", help="keep the executed notebook")
    kernel_opt(p)

    p = sub.add_parser("init", help="start an exam folder from your exam notebook, or from a template")
    p.add_argument("folder", help="the exam folder (created if needed)")
    p.add_argument("--notebook", help="your exam notebook, as students get it")
    p.add_argument("--solutions", help="the same notebook, solved")
    p.add_argument("--template", choices=["sage", "python"], help="start from a working template instead")
    p.add_argument("--title")
    p.add_argument("--kernel")
    p.add_argument("--yes", action="store_true", help="ask nothing: take what is detected and the defaults")
    p.add_argument("--force", action="store_true", help="overwrite config.json and grader.py if they exist")

    args = ap.parse_args(argv)
    if args.command == "init":
        from .init import main as init_main
        init_main(args)
        return 0
    try:
        cfg = load_config(args.config)
    except ConfigError as e:
        sys.exit(f"cellmark: {e}")
    kernel = getattr(args, "kernel", None) or os.environ.get("CELLMARK_KERNEL")
    if kernel:
        cfg["kernel"]["name"] = kernel

    if args.command == "test":
        from .testing import run_test
        return run_test(cfg, out=args.out, force=args.force, verbose=args.verbose)
    if args.command == "try":
        from .testing import try_notebook
        return try_notebook(cfg, args.notebook, sid=args.id, keep=args.keep)

    if args.command in ("serve", "import-review"):
        paths = Paths(cfg, out=args.out)
        paths.ensure()
        if args.command == "serve":
            from .serve import serve
            serve(cfg, paths, host=args.host, port=args.port, open_browser=args.open, out=args.out)
            return 0
        from .review.importing import import_review
        conflicts = import_review(cfg, paths, args.files, prefer="incoming" if args.prefer_incoming else "current",
                                  dry_run=args.dry_run)
        if not args.dry_run:
            args.only = None
            _steps(cfg, paths, args)["report"]()
        return 1 if conflicts else 0

    args.only = set(args.only.split(",")) if args.only else None
    paths = Paths(cfg, out=args.out, submissions=args.dir)
    paths.ensure()
    steps = _steps(cfg, paths, args)
    if args.command == "all":
        names = (["intake"] if not args.dir else []) + ["prepare", "run", "collect", "report"]
        for name in names:
            print(f"== {name}")
            r = steps[name]()
            if name == "intake" and r:
                print(f"  {r} intake problem(s): see above")
        return 0
    r = steps[args.command]()
    return 1 if args.command == "intake" and r else 0


if __name__ == "__main__":
    sys.exit(main())
