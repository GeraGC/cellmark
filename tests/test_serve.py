import json
import threading
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer

import pytest

from cellmark.config import Paths, load_config
from cellmark.review import store
from cellmark.serve import App, Handler

from .conftest import write_config


@pytest.fixture
def server(tmp_path):
    cfg = load_config(write_config(tmp_path))
    paths = Paths(cfg)
    paths.ensure()
    (tmp_path / "site").mkdir(exist_ok=True)
    (tmp_path / "site" / "index.html").write_text("<p>hi</p>")
    app = App(cfg, paths, token="secret", log=lambda *a: None)
    Handler.app = app
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(tmp_path / "site")))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", paths
    httpd.shutdown()
    httpd.server_close()


def call(base, path, body=None, token="secret"):
    req = urllib.request.Request(base + path, method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Cellmark-Token": token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return r.status, json.loads(r.read()), r.headers


def test_token_required(server):
    base, _ = server
    with pytest.raises(urllib.error.HTTPError) as e:
        call(base, "/api/state", token="wrong")
    assert e.value.code == 403
    with urllib.request.urlopen(base + "/index.html") as r:  # static files need no token
        assert r.read() == b"<p>hi</p>" and r.headers["Cache-Control"] == "no-store"


def test_edits_saved_and_conflicts(server):
    base, paths = server
    st, data, _ = call(base, "/api/state")
    assert data["review"]["students"] == {}
    e = {"type": "subpart", "student": "7", "key": "1a.x", "score": 0.5, "reviewed": True, "by": "ann",
         "at": "2026-01-01T10:00:00Z", "base_at": None, "auto_score": 0}
    st, res, _ = call(base, "/api/edits", {"edits": [e]})
    assert len(res["applied"]) == 1
    assert store.load(paths.review)["students"]["7"]["subparts"]["1a.x"]["score"] == 0.5
    other = dict(e, by="bob", score=1, at="2026-01-01T11:00:00Z")
    st, res, _ = call(base, "/api/edits", {"edits": [other]})
    assert res["conflicts"] and res["conflicts"][0]["current"]["by"] == "ann"
    st, res, _ = call(base, "/api/edits", {"edits": [dict(e, key="9z.q")]})
    assert res["invalid"]


def test_config_saved_only_when_valid(server):
    base, paths = server
    import os
    cfg_path = os.path.join(os.path.dirname(paths.review), "..", "config.json")
    good = {"title": "New title", "parts": {"1a": {"points": 3, "subparts": {"x": "X"}}}}
    st, res, _ = call(base, "/api/config", {"config": good})
    assert res == {"ok": True}
    with open(cfg_path) as f:
        assert json.load(f)["title"] == "New title"
    st, res, _ = call(base, "/api/config", {"config": {"parts": {"1a": {"points": -1}}}})
    assert not res["ok"] and "points" in res["problems"][0]
    with open(cfg_path) as f:
        assert json.load(f)["title"] == "New title"  # unchanged
    assert any(fn.startswith("config.json.") and fn.endswith(".bak") for fn in os.listdir(os.path.dirname(cfg_path)))
