"""The deployed-site smoke test, run against the real apps in-process (never the network)."""

import functools

import httpx
import pytest
from fastapi.testclient import TestClient

from gstagent import dashboard, smoke, workspaces
from gstagent.mock_gstn.app import app as mock_app

BASE = "http://testserver"


@pytest.fixture
def page(tmp_path, monkeypatch):
    """A built frontend, so / is served even on a checkout that never ran `npm run build`."""
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>Vouchsafe</title>")
    monkeypatch.setattr(dashboard, "DIST", dist)


def test_a_healthy_demo_is_ok(page):
    TestClient(mock_app).post("/mock-gstn/reset")
    client = TestClient(dashboard.make_app())
    seen = []

    def get(url, **kw):
        seen.append(kw.get("timeout"))
        return client.get(url)  # TestClient takes no timeout

    assert smoke.check(BASE, get) == []
    assert seen and set(seen) == {60}  # the free host can take a minute to wake


def test_real_mode_keeps_signed_out_visitors_out(tmp_path):
    client = TestClient(workspaces.make_real_app(tmp_path, functools.partial(dashboard.make_app)))
    problems = smoke.check(BASE + "/", lambda url, **kw: client.get(url))
    # the real app serves frontend/dist itself; that folder only exists after `npm run build`
    assert [p for p in problems if not p.startswith("The home page")] == []


def fake(answers: dict[str, httpx.Response]):
    """A site that answers each path with the given response (404 for anything else)."""
    return lambda url, **kw: answers.get(url.removeprefix(BASE), httpx.Response(404))


HTML = httpx.Response(200, html="<!doctype html>")
DEMO = httpx.Response(200, json={"mode": "demo"})
REAL = httpx.Response(200, json={"mode": "real"})
CASES = httpx.Response(200, json={"cases": [{"case_id": "W1:x"}]})
SIGNED_OUT = httpx.Response(401, json={"detail": "Please sign in."})


def test_the_fakes_are_healthy_when_nothing_is_broken():
    assert smoke.check(BASE, fake({"/": HTML, "/api/mode": DEMO, "/api/cases": CASES})) == []
    assert smoke.check(BASE, fake({"/": HTML, "/api/mode": REAL, "/api/me": SIGNED_OUT})) == []


@pytest.mark.parametrize("answers, problem", [
    ({"/": httpx.Response(500), "/api/mode": DEMO, "/api/cases": CASES},
     "The home page (/) answered 500, not 200."),
    ({"/": httpx.Response(200, json={}), "/api/mode": DEMO, "/api/cases": CASES},
     "The home page (/) is not a web page. Check that the frontend was built."),
    ({"/": HTML, "/api/mode": httpx.Response(500)},
     "The mode check (/api/mode) answered 500, not 200."),
    ({"/": HTML, "/api/mode": httpx.Response(200, json={"mode": "test"})},
     "The mode check (/api/mode) says 'test', not 'demo' or 'real'."),
    ({"/": HTML, "/api/mode": httpx.Response(200, text="not json")},
     "The mode check (/api/mode) says None, not 'demo' or 'real'."),
    ({"/": HTML, "/api/mode": DEMO, "/api/cases": httpx.Response(500)},
     "The case list (/api/cases) answered 500, not 200."),
    ({"/": HTML, "/api/mode": DEMO, "/api/cases": httpx.Response(200, json={"cases": []})},
     "The demo has no cases (/api/cases). Press Reset scenario, or restart the site."),
    ({"/": HTML, "/api/mode": REAL, "/api/me": httpx.Response(200, json={"id": 1})},
     "Signed out, /api/me answered 200, not 401. Anyone could get in without signing in."),
])
def test_each_broken_check_gets_a_plain_message(answers, problem):
    assert smoke.check(BASE, fake(answers)) == [problem]


def test_a_site_that_does_not_answer():
    def down(url, **kw):
        raise httpx.ConnectError("refused")

    assert smoke.check(BASE, down) == [
        f"{BASE} did not answer (ConnectError). Check the address and that the site is running."]


def test_main_prints_ok_or_the_problems_and_sets_the_exit_code(monkeypatch, capsys):
    monkeypatch.setattr(smoke, "check", lambda url: [])
    assert smoke.main(["https://example.test"]) == 0 and capsys.readouterr().out == "OK\n"
    monkeypatch.setattr(smoke, "check", lambda url: ["One.", "Two."])
    assert smoke.main(["https://example.test"]) == 1 and capsys.readouterr().out == "One.\nTwo.\n"
    assert smoke.main([]) == 2 and "Usage" in capsys.readouterr().out
