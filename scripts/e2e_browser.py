"""Playwright end-to-end audit of the X-Ray dashboard.

Runs against an already-running server (default http://127.0.0.1:8017).

Note on waiting: the dashboard ships `script-src 'self'`, so Playwright's
`wait_for_function` (which compiles its predicate with in-page eval) is blocked.
We poll with `page.evaluate` over CDP instead of weakening the CSP.
"""

from __future__ import annotations

import json
import os
import sys
import time

from playwright.sync_api import Page, sync_playwright

BASE = os.environ.get("XRAY_BASE_URL", "http://127.0.0.1:8017")
CHANNEL = os.environ.get("XRAY_BROWSER", "msedge")

failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    print(f"{'pass' if condition else 'FAIL':5} {name}{(' :: ' + detail) if detail else ''}")
    if not condition:
        failures.append(name)


def poll(page: Page, expression: str, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if page.evaluate(f"(() => {{ try {{ return !!({expression}); }} catch (e) {{ return false; }} }})()"):
                return True
        except Exception:
            pass
        page.wait_for_timeout(120)
    return False


def main() -> int:
    console_errors: list[str] = []
    failed_requests: list[str] = []

    with sync_playwright() as p:
        launch_options = {"headless": True}
        if CHANNEL and CHANNEL != "chromium":
            launch_options["channel"] = CHANNEL
        browser = p.chromium.launch(**launch_options)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on(
            "console",
            lambda msg: console_errors.append(f"{msg.type}: {msg.text}")
            if msg.type == "error"
            else None,
        )
        page.on("pageerror", lambda exc: console_errors.append(f"pageerror: {exc}"))
        page.on(
            "response",
            lambda response: failed_requests.append(f"{response.status} {response.url}")
            if response.status >= 400
            else None,
        )

        page.goto(BASE, wait_until="networkidle")
        check("page title", "X-Ray" in page.title(), page.title())
        check("fingerprint rendered", "sha256" in page.inner_text("#snapshot-hash"))

        graph_ready = poll(page, "window.XRayGraph && window.XRayGraph.instance()"
                                 " && window.XRayGraph.instance().nodes().length > 0")
        check("graph instantiates", graph_ready)
        if graph_ready:
            nodes = page.evaluate("window.XRayGraph.instance().nodes().length")
            edges = page.evaluate("window.XRayGraph.instance().edges().length")
            check("graph nodes rendered", nodes == 9, f"{nodes} nodes")
            check("graph edges rendered", edges == 7, f"{edges} edges")
            dead = page.evaluate(
                "window.XRayGraph.instance().nodes()"
                ".filter(n => n.data('dead')).map(n => n.id())"
            )
            check("dead program highlighted", dead == ["CBACT01C"], str(dead))

        page.click('[data-view="diff"]')
        page.click('#program-tabs button:has-text("CBACT04C")')
        rules_ready = poll(page, "document.querySelectorAll('#rule-pane article').length === 2")
        check("extracted rules rendered", rules_ready,
              f"{page.locator('#rule-pane article').count()} rules")
        check("cobol source visible", "COMPUTE" in page.inner_text("#cobol-pane"))
        check("java service visible", "@Service" in page.inner_text("#java-pane"))
        check(
            "rounding visible in generated java",
            "RoundingMode.DOWN" in page.inner_text("#java-pane"),
        )

        page.click('[data-view="parity"]')
        parity_ready = poll(page, "document.querySelectorAll('#parity-rows tr').length === 10")
        check("parity matrix rendered", parity_ready)
        percent = page.inner_text("#parity-percent").strip()
        check("parity figure", percent == "100.00%", percent)
        check("parity rows", page.locator("#parity-rows tr").count() == 10)
        junit_text = page.inner_text("#junit-note")
        check("junit badge shows executed count", "10/10" in junit_text, junit_text)

        previous = page.evaluate("getComputedStyle(document.body).backgroundColor")
        page.click("#theme-toggle")
        page.wait_for_timeout(150)
        is_dark = page.evaluate("document.documentElement.classList.contains('dark')")
        current = page.evaluate("getComputedStyle(document.body).backgroundColor")
        check("theme switch applies dark", is_dark and current != previous, current)

        upload_inputs = page.locator('input[type="file"]').count()
        print(f"note  upload surface present: {upload_inputs} file input(s)")

        check("no console errors", not console_errors, "; ".join(console_errors[:3]))
        check("no failed requests", not failed_requests, "; ".join(failed_requests[:3]))

        browser.close()

    print(json.dumps({"failures": failures, "console_errors": console_errors}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
