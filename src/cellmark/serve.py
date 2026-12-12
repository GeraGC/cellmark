"""`cellmark serve`: the site plus a small API, so the grading mode saves straight into review/review.json.

    GET  /api/state     {"exam_id", "build_id", "review"}
    POST /api/edits     {"edits": [...]} -> {"applied": [...], "conflicts": [...], "skipped": [...], "invalid": [...]}
    POST /api/rebuild   recompute the marks and rebuild site/ and output/

Every API call needs the header X-Cellmark-Token with the token printed at start (the page takes it from the URL
it was opened with). The server listens on 127.0.0.1 unless --host says otherwise; it has no other access
control, so only open it to a network you trust. Each edit is journalled (review/review.log.jsonl); review.json
is backed up once when the server starts.
"""
import json
import os
import secrets
import shutil
import sys
import threading
import webbrowser
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from .review import merge, store

MAX_BODY = 5 * 1024 * 1024


class Handler(SimpleHTTPRequestHandler):
    app = None  # the App, set by serve()

    def log_message(self, fmt, *args):  # quiet: only errors
        if args and isinstance(args[1], str) and args[1][:1] in "45":
            super().log_message(fmt, *args)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorised(self):
        if secrets.compare_digest(self.headers.get("X-Cellmark-Token", ""), self.app.token):
            return True
        self._json(403, {"error": "missing or wrong token: open the URL printed by `cellmark serve`"})
        return False

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/api/"):
            if not self._authorised():
                return
            if self.path.split("?")[0] == "/api/state":
                return self._json(200, self.app.state())
            return self._json(404, {"error": "unknown API call"})
        return super().do_GET()

    def do_POST(self):  # noqa: N802
        if not self.path.startswith("/api/"):
            return self._json(404, {"error": "not found"})
        if not self._authorised():
            return
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._json(413, {"error": "too large"})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return self._json(400, {"error": "invalid JSON"})
        path = self.path.split("?")[0]
        if path == "/api/edits":
            edits = body.get("edits")
            if not isinstance(edits, list):
                return self._json(400, {"error": "expected {\"edits\": [...]}"})
            return self._json(200, self.app.apply(edits))
        if path == "/api/config":
            if not isinstance(body.get("config"), dict):
                return self._json(400, {"error": "expected {\"config\": {...}}"})
            return self._json(200, self.app.save_config(body["config"]))
        if path == "/api/rebuild":
            try:
                self.app.rebuild()
            except Exception as e:  # noqa: BLE001
                return self._json(500, {"error": f"{type(e).__name__}: {e}"})
            return self._json(200, {"ok": True})
        return self._json(404, {"error": "unknown API call"})


class App:
    def __init__(self, cfg, paths, token=None, log=print, out=None):
        self.cfg, self.paths, self.log, self.out = cfg, paths, log, out
        self.token = token or secrets.token_urlsafe(18)
        self.lock = threading.Lock()

    def state(self):
        with self.lock:
            review = store.load(self.paths.review)
        review["exam_id"] = review.get("exam_id") or self.cfg["exam_id"]
        build_id = None
        exam_js = os.path.join(self.paths.site, "data", "exam.js")
        if os.path.exists(exam_js):
            with open(exam_js, encoding="utf-8") as f:
                txt = f.read()
            try:
                build_id = json.loads(txt.split("CELLMARK.exam = ", 1)[1].rstrip().rstrip(";")).get("build_id")
            except (IndexError, ValueError):
                build_id = None
        return {"exam_id": self.cfg["exam_id"], "build_id": build_id, "review": review}

    def apply(self, edits):
        with self.lock:
            review = store.load(self.paths.review)
            review.setdefault("exam_id", self.cfg["exam_id"])
            applied, conflicts, skipped, invalid = merge.apply_edits(review, edits, "serve",
                                                                     journal_path=self.paths.review, cfg=self.cfg)
            if applied:
                store.save(self.paths.review, review, backup=False)
        for c in conflicts:
            self.log(f"  [conflict] {c['edit'].get('student')} {c['edit'].get('key') or c['edit'].get('part')}: "
                     f"kept {c['current'].get('by')}'s version")
        return {"applied": applied, "conflicts": conflicts, "skipped": skipped, "invalid": invalid}

    def save_config(self, raw):
        """Check a new config (by loading it, as cellmark would) and write it, keeping a backup of the old one."""
        from .config import ConfigError, Paths, load_config
        tmp = os.path.join(self.cfg.root, f".config-{secrets.token_hex(4)}.json")
        with self.lock:
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(raw, f, indent=2, ensure_ascii=False)
                    f.write("\n")
                try:
                    load_config(tmp)
                except ConfigError as e:
                    return {"ok": False, "problems": [ln.strip() for ln in str(e).splitlines()[1:]] or [str(e)]}
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                shutil.copy2(self.cfg.path, f"{self.cfg.path}.{stamp}.bak")
                os.replace(tmp, self.cfg.path)
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
            self.cfg = load_config(self.cfg.path)
            self.paths = Paths(self.cfg, out=self.out)
        self.log(f"  config saved ({self.cfg.path}; previous one kept as .bak)")
        return {"ok": True}

    def rebuild(self):
        from .export.tables import compute, write_tables
        from .site import build_site
        with self.lock:
            summary = compute(self.cfg, self.paths, log=self.log)
            write_tables(self.cfg, self.paths, summary, log=self.log)
            build_site(self.cfg, self.paths, summary, log=self.log)


def serve(cfg, paths, host="127.0.0.1", port=8765, open_browser=False, log=print, out=None):
    app = App(cfg, paths, log=log, out=out)
    if not os.path.exists(os.path.join(paths.site, "grade.html")):
        log("  building the site first...")
        app.rebuild()
    if os.path.exists(paths.review):  # one backup per session; every edit is also journalled
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(paths.review, f"{paths.review}.{stamp}.bak")
    Handler.app = app
    httpd = ThreadingHTTPServer((host, port), partial(Handler, directory=paths.site))
    shown = "127.0.0.1" if host in ("0.0.0.0", "") else host
    url = f"http://{shown}:{httpd.server_address[1]}/grade.html#token={app.token}"
    log(f"  serving {paths.site}\n  grading mode: {url}\n  (the token in the URL is needed to save; Ctrl+C stops)")
    if host not in ("127.0.0.1", "localhost", "::1"):
        log("  [warn] listening beyond this computer: anyone with the URL (and token) can change marks")
    sys.stdout.flush()  # the URL must show up at once, also when the output goes to a file or a pipe
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log("  stopped")
    finally:
        httpd.server_close()
    return httpd
