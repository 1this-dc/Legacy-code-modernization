"""Render the architecture plate to SVG, PDF and PNG for inspection."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pypdfium2 as pdfium
from playwright.sync_api import sync_playwright

from architecture import render_svg

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "sample-bank.json"
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "out"


def font_faces() -> str:
    faces = [
        ("Plex Serif", "plex-serif-400.woff2", 400),
        ("Plex Serif", "plex-serif-600.woff2", 600),
        ("Plex Sans", "plex-sans-400.woff2", 400),
        ("Plex Sans", "plex-sans-600.woff2", 600),
        ("Plex Mono", "plex-mono-400.woff2", 400),
    ]
    rules = []
    for family, filename, weight in faces:
        encoded = base64.b64encode((FONTS / filename).read_bytes()).decode("ascii")
        rules.append(
            f"@font-face {{ font-family: '{family}'; font-weight: {weight}; "
            f"font-style: normal; src: url(data:font/woff2;base64,{encoded}) format('woff2'); }}"
        )
    return "\n".join(rules)


def build_html(svg: str) -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>X-Ray Architecture Plate</title>
<style>
{font_faces()}
@page {{ size: 11in 8.5in; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; background: { '#F2EEE3' }; }}
body {{ width: 11in; height: 8.5in; display: flex; align-items: center; justify-content: center; }}
svg {{ width: 10.5in; height: auto; display: block; }}
</style></head><body>{svg}</body></html>"""


def main() -> int:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    svg = render_svg(data)
    OUT.mkdir(exist_ok=True)
    svg_path = OUT / "architecture-plate.svg"
    svg_path.write_text(svg, encoding="utf-8")
    html_path = OUT / "architecture-plate.html"
    html_path.write_text(build_html(svg), encoding="utf-8")

    pdf_path = OUT / "architecture-plate.pdf"
    png_path = OUT / "architecture-plate.png"
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1680, "height": 1200}, device_scale_factor=1)
        page.goto(html_path.resolve().as_uri(), wait_until="load")
        page.wait_for_function("document.fonts.status === 'loaded'")
        page.pdf(
            path=str(pdf_path),
            width="11in",
            height="8.5in",
            print_background=True,
            margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
            prefer_css_page_size=True,
        )
        browser.close()

    pdf = pdfium.PdfDocument(str(pdf_path))
    page = pdf[0]
    page.render(scale=1.7).to_pil().save(png_path)
    print(f"svg  {svg_path}  {svg_path.stat().st_size} bytes")
    print(f"pdf  {pdf_path}  {pdf_path.stat().st_size} bytes  pages={len(pdf)}")
    print(f"png  {png_path}  {png_path.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
