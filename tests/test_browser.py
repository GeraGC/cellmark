"""The grading mode in a real browser (Playwright + Chromium), in both save modes. Skipped without Playwright."""
import json
import threading
from functools import partial
from http.server import ThreadingHTTPServer

import pytest

from cellmark.cli import main
from cellmark.config import Paths, load_config
from cellmark.review import store
from cellmark.serve import App, Handler

pw = pytest.importorskip("playwright.sync_api")
pytestmark = [pytest.mark.browser, pytest.mark.kernel]


@pytest.fixture
def browser():
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"no Playwright browser: {e}")
        yield b
        b.close()


def page_for(browser, url):
    ctx = browser.new_context(accept_downloads=True)
    ctx.add_init_script("localStorage.setItem('cellmark:reviewer', 'Tester')")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    page.wait_for_selector("#g-pts, .gcard, #app p")
    return page, errors


def test_local_mode_export_and_import(numpy_example, monkeypatch, browser, tmp_path):
    monkeypatch.chdir(numpy_example)
    assert main(["all", "--dir", "tests/submissions"]) == 0
    site = numpy_example / "site"
    page, errors = page_for(browser, f"file://{site}/grade.html#q=1b.consistent")
    # the queue holds the flagged answers of 1b, by surname: 100046 (PARAMS_MISMATCH), 100024 (NO_CODE)
    assert page.locator(".strip button").count() == 2
    assert "100046" in page.inner_text(".gcard h3")
    page.keyboard.press("a")  # accept the automatic mark: reviewed, next
    page.wait_for_function("document.querySelector('.savebar.warn') !== null")
    assert "100024" in page.inner_text(".gcard h3")  # moved to the second one
    page.fill("#g-com", "Check your parameters.")
    page.locator("#g-com").dispatch_event("change")
    page.wait_for_timeout(200)
    page.fill("#g-pts", "0,75")
    page.press("#g-pts", "Enter")
    page.wait_for_timeout(300)
    assert "100024" in page.inner_text(".gcard h3")  # the last one stays on screen
    assert "3 change" in page.inner_text("#savebar")
    with page.expect_download() as dl:
        page.click("#sb-export")
    path = tmp_path / "export.json"
    dl.value.save_as(path)
    data = json.loads(path.read_text())
    assert data["exam_id"] == "sample-numpy" and data["reviewer"] == "Tester"
    assert len(data["subparts"]) == 2 and len(data["comments"]) == 1
    assert not errors
    # the teacher imports it: review.json, the marks and the site are updated
    assert main(["import-review", str(path)]) == 0
    cfg = load_config("config.json")
    review = store.load(Paths(cfg).review)
    by_student = {sid: e["subparts"].get("1b.consistent") for sid, e in review["students"].items()}
    assert (by_student["100046"]["score"], by_student["100046"]["reviewed"]) == (None, True)
    assert (by_student["100024"]["score"], by_student["100024"]["reviewed"]) == (0.5, True)
    assert review["students"]["100024"]["comments"]["1b"]["text"] == "Check your parameters."
    grades = dict(line.split(",") for line in (numpy_example / "output" / "grades.csv").read_text().split()[1:])
    assert grades["100024"] == "1.75"  # 1b: 1.0 (2 of 3 right) -> 0.75 by hand
    assert grades["100046"] == "9.00"  # automatic mark accepted
    # reopening the rebuilt site: the browser's copies are now in the site, nothing left to export
    page.reload()
    page.wait_for_selector(".gcard, #app p")
    assert "warn" not in (page.get_attribute("#savebar > div", "class") or "")


def test_server_mode_saves_and_reports_conflicts(numpy_example, monkeypatch, browser):
    monkeypatch.chdir(numpy_example)
    assert main(["all", "--dir", "tests/submissions"]) == 0
    cfg = load_config("config.json")
    paths = Paths(cfg)
    app = App(cfg, paths, token="tok", log=lambda *a: None)
    Handler.app = app
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=paths.site))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{httpd.server_address[1]}/grade.html#token=tok&q=1d.general"
        page, errors = page_for(browser, url)
        assert "q=1d.general" in page.url and "token" not in page.url
        first = page.inner_text(".gcard h3")
        page.fill("#g-pts", "0.5")
        page.press("#g-pts", "Enter")
        page.wait_for_function("document.querySelector('.savebar').innerText.indexOf('Saved') >= 0")
        page.wait_for_timeout(300)
        review = store.load(paths.review)
        saved = [(sid, e["subparts"]["1d.general"]) for sid, e in review["students"].items()]
        assert len(saved) == 1 and saved[0][1]["score"] == 0.5 and saved[0][1]["by"] == "Tester"
        assert saved[0][0] in first
        # someone else changes the next student's 1d meanwhile; this page still has the old version
        sid2 = page.inner_text(".gcard h3").split("(")[1].split(")")[0]
        app.apply([{"type": "subpart", "student": sid2, "key": "1d.general", "score": 1, "reviewed": True,
                    "by": "Other", "at": "2030-01-01T00:00:00Z", "base_at": None}])
        page.fill("#g-pts", "0.2")
        page.press("#g-pts", "Enter")
        page.wait_for_function("document.querySelector('.savebar .msg').innerText.length > 0")
        assert sid2 in page.inner_text(".savebar .msg")
        assert store.load(paths.review)["students"][sid2]["subparts"]["1d.general"]["by"] == "Other"
        assert not errors
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_identical_answers_and_undo(numpy_example, monkeypatch, browser):
    monkeypatch.chdir(numpy_example)
    assert main(["all", "--dir", "tests/submissions"]) == 0
    page, errors = page_for(browser, f"file://{numpy_example}/site/grade.html#q=1a.rank&f=all")
    # 100035, 100046 and 100057 all answered the solution's rank (same answer, same verdict); 100013 typed "3"
    # and 100024 gave 4: not grouped with them
    assert "100035" in page.inner_text(".gcard h3")
    assert "2 other student" in page.inner_text(".identical")
    page.keyboard.press("h")
    page.click(".identical button")
    page.wait_for_function("document.querySelector('.savebar').innerText.indexOf('3 change') >= 0")
    page.keyboard.press("u")  # undo the last of them
    page.wait_for_function("document.querySelector('.savebar').innerText.indexOf('2 change') >= 0")
    assert not errors


def test_queue_navigation(numpy_example, monkeypatch, browser):
    """Choosing another question or student in the list, the buttons and the n / p keys all change the queue."""
    monkeypatch.chdir(numpy_example)
    assert main(["all", "--dir", "tests/submissions"]) == 0
    page, errors = page_for(browser, f"file://{numpy_example}/site/grade.html#q=1a.rank&f=all")
    keys = page.eval_on_selector_all("#g-key option", "els => els.map(e => e.value)")
    page.select_option("#g-key", keys[2])
    page.wait_for_function(f"location.hash.indexOf('q={keys[2]}') >= 0")
    assert page.input_value("#g-key") == keys[2]
    page.keyboard.press("n")  # with the filter "all", every question has a queue
    page.wait_for_function(f"location.hash.indexOf('q={keys[3]}') >= 0")
    page.click("#g-prev")
    page.wait_for_function(f"location.hash.indexOf('q={keys[2]}') >= 0")
    page.check("input[name=mode][value=student]")
    page.wait_for_selector("#g-student")
    ids = page.eval_on_selector_all("#g-student option", "els => els.map(e => e.value)")
    assert page.input_value("#g-student") == ids[0]
    page.click("#g-next")
    page.wait_for_function(f"location.hash.indexOf('s={ids[1]}') >= 0")
    page.keyboard.press("p")
    page.wait_for_function(f"location.hash.indexOf('s={ids[0]}') >= 0")
    page.keyboard.press("p")  # nothing before the first one: a message, and we stay
    page.wait_for_function("document.querySelector('.savebar').innerText.indexOf('No more students') >= 0")
    page.select_option("#g-student", ids[-1])
    page.wait_for_function(f"location.hash.indexOf('s={ids[-1]}') >= 0")
    assert not errors


def test_config_page(numpy_example, monkeypatch, browser, tmp_path):
    monkeypatch.chdir(numpy_example)
    assert main(["report"]) == 0  # no results yet: the site is still built, with the config page
    # from disk: edit, then download
    page, errors = page_for(browser, f"file://{numpy_example}/site/config.html")
    box = page.locator(".cpart[data-part='1a']")
    box.locator(".ppts").fill("2")
    box.locator(".ppts").dispatch_event("change")
    page.locator("details.cgroup", has_text="Exam-specific flags").locator("summary").click()
    page.click("#addflag")
    page.locator(".fdesc").last.fill("a flag for reviewers")
    page.locator(".fdesc").last.dispatch_event("change")
    assert "Total: 11" in page.inner_text("details.cgroup >> nth=1")
    page.locator("details.cgroup", has_text="Jupyter url").locator("summary").click()
    page.check("[data-path='site.sagebrush']")  # a yes/no field
    with page.expect_download() as dl:
        page.click("#cfg-save")
    out = tmp_path / "config.json"
    dl.value.save_as(out)
    new = json.loads(out.read_text())
    assert new["parts"]["1a"]["points"] == 2 and new["flags"]["NEW_FLAG"] == "a flag for reviewers"
    assert new["site"]["sagebrush"] is True
    old = json.loads((numpy_example / "config.json").read_text())
    assert new["parts"]["2d"] == old["parts"]["2d"] and new["test"] == old["test"]  # the rest untouched
    assert not errors
    # under the server: saved after checking it
    cfg = load_config("config.json")
    app = App(cfg, Paths(cfg), token="tok", log=lambda *a: None)
    Handler.app = app
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=Paths(cfg).site))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        page, errors = page_for(browser, f"http://127.0.0.1:{httpd.server_address[1]}/config.html#token=tok")
        page.wait_for_selector("#cfg-save")
        page.fill("[data-path='title']", "Renamed exam")
        page.locator("[data-path='title']").dispatch_event("change")
        page.click("#cfg-save")
        page.wait_for_function("document.querySelector('.savebar .msg').innerText.length > 0")
        assert json.loads((numpy_example / "config.json").read_text())["title"] == "Renamed exam"
        assert not errors
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_sagebrush_links(numpy_example, monkeypatch, browser):
    monkeypatch.chdir(numpy_example)
    cfg = json.loads((numpy_example / "config.json").read_text())
    cfg.setdefault("site", {})["sagebrush"] = True
    (numpy_example / "config.json").write_text(json.dumps(cfg))
    assert main(["all", "--dir", "tests/submissions"]) == 0
    page, errors = page_for(browser, f"file://{numpy_example}/site/student.html?id=100024")
    page.wait_for_selector("div.code a.sb")
    links = page.eval_on_selector_all("a.sb", "els => els.map(e => [e.href, e.rel, e.target])")
    assert len(links) == 1 + len(cfg["parts"])  # the whole notebook, and one per part
    assert all(h.startswith("https://sagebrush.space/#z=") and "noreferrer" in r and t == "_blank" for h, r, t in links)
    page, errors2 = page_for(browser, f"file://{numpy_example}/site/grade.html#q=1a.rank&f=all")
    page.wait_for_selector("#g-code a.sb")
    assert not errors and not errors2


def test_maths_render_offline(numpy_example, monkeypatch, browser, tmp_path):
    """The bundled MathJax typesets with no network at all; a report on its own falls back to the CDN."""
    import shutil
    monkeypatch.chdir(numpy_example)
    assert main(["all", "--dir", "tests/submissions"]) == 0
    ctx = browser.new_context()
    requested = []

    def block(route):
        requested.append(route.request.url)
        route.abort()
    ctx.route("http*://**", block)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"file://{numpy_example}/site/student.html?id=100024")
    page.wait_for_selector("mjx-container svg", state="attached", timeout=20000)
    report = sorted((numpy_example / "site" / "reports").iterdir())[0]
    page.goto(report.as_uri())
    page.wait_for_selector("mjx-container svg", state="attached", timeout=20000)
    assert not requested and not errors
    alone = tmp_path / "alone"
    alone.mkdir()
    shutil.copy(report, alone / report.name)
    page.goto((alone / report.name).as_uri())
    page.wait_for_function("document.querySelector('script[src*=\"cdn.jsdelivr.net\"]') !== null")
