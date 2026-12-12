"""P1-4: full browser bearer-auth lifecycle, plus the empty-graph render.

This test starts a real ``xray serve`` process with bearer auth, drives the
dashboard in Chromium, rejects one bad token, then reloads and enters the valid
token. It checks the browser dialog, the 401/200 responses, session-only token
storage, and that no stack trace reaches the page or an API response.

The second test renders an empty graph over a loaded one and requires the old
cytoscape instance to be destroyed and the empty note to replace it.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from xray import pipeline

ROOT = Path(__file__).resolve().parents[2]
FX = ROOT / "fixtures/carddemo"
TOKEN = "pilot-browser-token"
BAD_TOKEN = "definitely-not-the-token"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_json(url: str, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                return json.loads(response.read().decode("utf-8"))
        except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
            last_error = exc
            time.sleep(0.1)
    raise AssertionError(f"server did not become ready: {last_error}")


@pytest.fixture(scope="module")
def auth_server(tmp_path_factory):
    snapshot = tmp_path_factory.mktemp("browser-auth-snap")
    pipeline.analyze(FX, snapshot)

    port = _free_port()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "xray",
            "serve",
            "--snapshot",
            str(snapshot),
            "--token",
            TOKEN,
            "--port",
            str(port),
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        _wait_for_json(f"{base}/api/health")
        yield base
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def _poll(page, expression: str, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if page.evaluate(f"(() => {{ try {{ return !!({expression}); }} catch (e) {{ return false; }} }})()"):
                return True
        except Exception:
            pass
        page.wait_for_timeout(120)
    return False


def _wait_until(predicate, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


def _launch_browser(runtime):
    try:
        return runtime.chromium.launch(headless=True)
    except Exception as first_error:
        # Playwright 1.65 prefers its bundled headless shell. Use the
        # project's installed Chromium channel when those binaries are
        # not present (the same fallback scripts/e2e_browser.py uses).
        browser = None
        last_error: Exception = first_error
        channels = [os.environ.get("XRAY_BROWSER", "msedge")]
        channels.append("chrome")
        for channel in dict.fromkeys(channels):
            try:
                browser = runtime.chromium.launch(headless=True, channel=channel)
                break
            except Exception as exc:
                last_error = exc
        if browser is None:
            try:
                browser = runtime.chromium.launch(
                    headless=True, executable_path=runtime.chromium.executable_path
                )
            except Exception as exc:
                last_error = exc
        if browser is None:  # browser binaries are a CI prerequisite
            message = f"Playwright Chromium unavailable: {last_error}"
            if os.environ.get("XRAY_REQUIRE_BROWSER") == "1":
                pytest.fail(message)
            pytest.skip(message)


def test_browser_bearer_lifecycle(auth_server):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runtime:
        browser = _launch_browser(runtime)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        responses: list[tuple[int, str]] = []
        page_errors: list[str] = []
        dialogs: list[str] = []

        page.on("response", lambda response: responses.append((response.status, response.url)))
        page.on("pageerror", lambda error: page_errors.append(str(error)))

        def handle_dialog(dialog) -> None:
            dialogs.append(dialog.message)
            dialog.accept(BAD_TOKEN if len(dialogs) == 1 else TOKEN)

        page.on("dialog", handle_dialog)

        # 1. The evidence endpoint is protected before any token is supplied.
        unauthenticated = page.request.get(f"{auth_server}/api/evidence")
        assert unauthenticated.status == 401
        assert unauthenticated.json() == {"detail": "authentication required"}
        assert "Traceback" not in unauthenticated.text()
        assert "File \"" not in unauthenticated.text()

        # An invalid token is rejected by the API, not reflected in an error page.
        bad = page.request.get(
            f"{auth_server}/api/evidence",
            headers={"Authorization": f"Bearer {BAD_TOKEN}"},
        )
        assert bad.status == 401
        assert "Traceback" not in bad.text()
        assert "File \"" not in bad.text()

        # 2. A 401 during boot opens the bearer-token prompt. The first attempt
        # is deliberately invalid; the prompt must return for a clean retry and
        # the UI must not crash or expose a stack trace.
        page.goto(auth_server, wait_until="domcontentloaded")
        assert _poll(page, "document.body")  # page is alive
        assert _poll(page, "typeof window.prompt === 'function'")
        assert _wait_until(lambda: len(dialogs) >= 2), (
            f"dashboard did not offer a retry after the invalid token: {dialogs}"
        )
        assert "Enter the local X-Ray API token" in dialogs[0]
        assert "Enter the local X-Ray API token" in dialogs[1]

        # 3. The second prompt accepts the valid token in the same session; no
        # page reload is needed and the dashboard now loads authenticated data.
        graph_ready = _poll(
            page,
            "window.XRayGraph && window.XRayGraph.instance()"
            " && window.XRayGraph.instance().nodes().length > 0",
        )
        assert graph_ready, "dashboard did not load data with the valid token"
        assert page.evaluate("sessionStorage.getItem('xray-api-token')") == TOKEN
        assert page.evaluate("localStorage.getItem('xray-api-token')") is None
        assert "9 nodes" in page.inner_text("#graph-counts")
        assert "Traceback" not in page.content()
        assert not page_errors, page_errors

        authenticated = page.request.get(
            f"{auth_server}/api/evidence",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        assert authenticated.status == 200
        assert authenticated.headers["cache-control"] == "no-store"
        assert authenticated.json()["snapshot"]["sha256"]

        statuses = {(status, url) for status, url in responses}
        assert any(status == 401 and url.endswith("/api/overview") for status, url in statuses)
        assert any(status == 200 and url.endswith("/api/overview") for status, url in statuses), (
            statuses,
            dialogs,
        )
        assert any(status == 200 and url.endswith("/api/graph") for status, url in statuses)

        browser.close()


def test_browser_empty_graph_clears_the_old_one(auth_server):
    """Regression: an empty snapshot must replace the previous graph.

    ``app.js`` passes whatever ``/api/graph`` returns to ``XRayGraph.render``.
    Before the fix, an empty graph returned before the old cytoscape instance
    was destroyed, so the old canvas stayed on screen. The test loads the real
    graph, renders an empty one in the same document, and requires the instance
    to be gone and the empty note to be shown. Rendering data again hides the
    note, so the empty state does not stick.
    """
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runtime:
        browser = _launch_browser(runtime)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept(TOKEN))

        page.goto(auth_server, wait_until="domcontentloaded")
        loaded = _poll(
            page,
            "window.XRayGraph && window.XRayGraph.instance()"
            " && window.XRayGraph.instance().nodes().length > 0",
        )
        assert loaded, "dashboard did not render the non-empty graph"
        assert page.locator("#graph-empty").is_hidden()

        page.evaluate("window.XRayGraph.render({nodes: [], edges: [], dead: []})")

        assert page.evaluate("window.XRayGraph.instance() === null"), (
            "an empty graph left the old cytoscape instance alive"
        )
        assert page.evaluate(
            "!document.getElementById('graph-empty').classList.contains('hidden')"
        ), "the empty note stayed hidden"
        assert page.locator("#graph-empty").is_visible()
        assert page.locator("#cy canvas").count() == 0, "the old canvas was not removed"

        page.evaluate(
            "window.XRayGraph.render({nodes: [{id: 'N1', label: 'N1', kind: 'program'}],"
            " edges: [], dead: []})"
        )
        assert page.evaluate("window.XRayGraph.instance().nodes().length === 1")
        assert page.locator("#graph-empty").is_hidden()
        assert not page_errors, page_errors

        browser.close()
