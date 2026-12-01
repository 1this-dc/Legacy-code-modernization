"""Render the executive brief to PDF and a proofing PNG via headless Edge.

The PDF is the deliverable: one page, Letter landscape, printed from the same
HTML that ships in docs/pitch/brief.html so the file stays editable.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs/pitch/brief.html"
PDF = ROOT / "Enterprise_Modernization_Brief.pdf"
PROOF = ROOT / "build/brief-proof.png"


def main() -> int:
    PROOF.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1056, "height": 816})
        page.goto(SOURCE.as_uri(), wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(250)

        overflow = page.evaluate(
            "(() => { const b = document.body;"
            " return { scrollH: b.scrollHeight, clientH: b.clientHeight,"
            " scrollW: b.scrollWidth, clientW: b.clientWidth }; })()"
        )
        page.screenshot(path=str(PROOF), full_page=False)
        page.pdf(
            path=str(PDF),
            width="11in",
            height="8.5in",
            print_background=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
            prefer_css_page_size=True,
        )
        browser.close()

    print(f"proof   {PROOF.relative_to(ROOT)}")
    print(f"pdf     {PDF.relative_to(ROOT)}  {PDF.stat().st_size} bytes")
    print(f"layout  {overflow}")
    if overflow["scrollH"] > overflow["clientH"] or overflow["scrollW"] > overflow["clientW"]:
        print("FAIL: content overflows the single page", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
