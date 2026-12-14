"""The landing page fits a phone, a tablet, and a desktop without sideways scroll."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "site" / "index.html"


def test_landing_page_fits_every_viewport():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch(headless=True)
        except Exception as exc:
            message = f"Playwright Chromium unavailable: {exc}"
            if os.environ.get("XRAY_REQUIRE_BROWSER") == "1":
                pytest.fail(message)
            pytest.skip(message)

        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(PAGE.as_uri())

            for width in (390, 768, 1440):
                page.set_viewport_size({"width": width, "height": 900})
                overflow = page.evaluate(
                    "document.documentElement.scrollWidth"
                    " - document.documentElement.clientWidth"
                )
                assert overflow <= 0, f"{width}px viewport overflows by {overflow}px"

            assert page.locator("h1").inner_text().strip() == "Proof, before production."

            # A phone can reach pricing, and the sticky header does not cover it.
            page.set_viewport_size({"width": 390, "height": 844})
            page.evaluate("document.documentElement.style.scrollBehavior = 'auto'")
            page.locator("a.pricing-link").click()
            top = page.evaluate(
                "document.getElementById('pricing').getBoundingClientRect().top"
            )
            assert 60 <= top <= 120, f"pricing section starts at {top}px"
        finally:
            browser.close()
