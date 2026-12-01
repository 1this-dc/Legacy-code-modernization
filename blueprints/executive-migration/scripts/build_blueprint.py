"""Build a prospect-tailored Executive Migration Blueprint.

Usage:
    python scripts/build_blueprint.py
    python scripts/build_blueprint.py --data data/sample-bank.json --out ../../Executive_Migration_Blueprint.pdf

The workflow is deliberately data-first: replace the JSON, keep the design
system and the diagram, and rebuild. The diagram and gantt are generated from
the same data so module names, wave windows and the commercial terms cannot
drift between the page and its artwork.
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
from pathlib import Path

import pypdfium2 as pdfium
from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

from architecture import render_svg
from graphics import render_dataflow, render_gantt

BASE = Path(__file__).resolve().parents[1]
PROJECT = BASE.parents[1]
TEMPLATES = BASE / "templates"
FONTS = BASE / "assets" / "fonts"
OUT = BASE / "out"


def font_css() -> str:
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
            "@font-face { "
            f"font-family: '{family}'; font-weight: {weight}; font-style: normal; "
            f"src: url(data:font/woff2;base64,{encoded}) format('woff2'); "
            "font-display: block; }"
        )
    return "\n".join(rules)


def build_html(data: dict) -> tuple[str, str]:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("blueprint.html.j2")
    html = template.render(
        **data,
        fonts_css=font_css(),
        architecture_svg=render_svg(data),
        gantt_svg=render_gantt(data["sequence"]),
        dataflow_svg=render_dataflow(data),
    )
    return html, render_svg(data)


def pdf_metadata(path: Path, data: dict) -> None:
    reader = PdfReader(str(path))
    writer = PdfWriter(clone_from=reader)
    prospect = data["prospect"]["name"]
    writer.add_metadata(
        {
            "/Title": f"Executive Migration Blueprint - {prospect}",
            "/Author": "X-Ray Programs Office",
            "/Subject": f"Zero-downtime modernization from IBM z/OS COBOL to Spring Boot; 90-day paid pilot for {prospect}.",
            "/Keywords": "mainframe modernization, strangler fig, COBOL, Spring Boot, DB2, z/OS, CICS, migration, paid pilot",
            "/Creator": "X-Ray Modernization Economics / blueprint template 1.0",
        }
    )
    tmp = path.with_suffix(".tmp.pdf")
    with tmp.open("wb") as handle:
        writer.write(handle)
    tmp.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=str(BASE / "data" / "sample-bank.json"))
    parser.add_argument("--out", default=str(PROJECT / "Executive_Migration_Blueprint.pdf"))
    parser.add_argument("--no-pages", action="store_true", help="Skip PNG proofs")
    args = parser.parse_args()

    data_path = Path(args.data)
    out_path = Path(args.out)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    html, svg = build_html(data)

    OUT.mkdir(exist_ok=True)
    html_path = OUT / "blueprint.html"
    html_path.write_text(html, encoding="utf-8")
    (OUT / "architecture-plate.svg").write_text(svg, encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
        page.goto(html_path.resolve().as_uri(), wait_until="load")
        page.wait_for_function("document.fonts.status === 'loaded'")
        page.evaluate("document.fonts.ready")
        diagnostics = page.evaluate(
            """() => [...document.querySelectorAll('.page')].map((page) => {
                const body = page.querySelector('.page-body') || page;
                const rect = page.getBoundingClientRect();
                const bad = [...page.querySelectorAll('.page-body *')].filter((el) => {
                    if (el.closest('.pagefoot')) return false;
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && (r.right > rect.right - 10 || r.bottom > rect.bottom - 10);
                }).slice(0, 8).map((el) => ({
                    tag: el.tagName,
                    cls: el.className && String(el.className).slice(0, 40),
                    text: (el.textContent || '').trim().slice(0, 48),
                    right: Math.round(el.getBoundingClientRect().right),
                    bottom: Math.round(el.getBoundingClientRect().bottom),
                }));
                return {
                    page: page.dataset.page,
                    height: Math.round(rect.height),
                    width: Math.round(rect.width),
                    scrollHeight: body.scrollHeight,
                    clientHeight: body.clientHeight,
                    scrollWidth: body.scrollWidth,
                    clientWidth: body.clientWidth,
                    overflowing: bad,
                };
            })"""
        )
        page.pdf(
            path=str(out_path),
            width="11in",
            height="8.5in",
            print_background=True,
            margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
            prefer_css_page_size=True,
        )
        browser.close()

    pdf_metadata(out_path, data)

    reader = PdfReader(str(out_path))
    print(f"pdf   {out_path}  {out_path.stat().st_size} bytes  pages={len(reader.pages)}")
    if len(reader.pages) != 8:
        print(f"ERROR: expected 8 pages, got {len(reader.pages)}")
        return 1

    text_pages = []
    for index, pdf_page in enumerate(reader.pages, start=1):
        text = pdf_page.extract_text() or ""
        text_pages.append(text)
        box = pdf_page.mediabox
        print(f"page {index:02d}: {box.width:.0f}x{box.height:.0f}pt  chars={len(text)}")
    joined = "\n".join(text_pages)
    required = [
        data["prospect"]["name"],
        data["pilot"]["name"],
        data["pilot"]["price"],
        data["commercial"]["license"],
        "100% credited",
        data["data"]["headline"],
        "Spring Boot",
        "Strangler",
    ]
    missing = [item for item in required if item not in joined]
    print("metadata:", (reader.metadata or {}).get("/Title"))
    print("missing:", missing or "none")
    print("replacement chars:", joined.count("\ufffd"))

    for row in diagnostics:
        flag = "OVERFLOW" if (
            row["scrollHeight"] > row["clientHeight"] + 1
            or row["scrollWidth"] > row["clientWidth"] + 1
            or row["overflowing"]
        ) else "ok"
        print(f"layout {row['page']}: {flag}  body {row['clientHeight']}x{row['clientWidth']}  scroll {row['scrollHeight']}x{row['scrollWidth']}")
        if row["overflowing"]:
            for item in row["overflowing"]:
                print("   ", item)

    if not args.no_pages:
        pdf = pdfium.PdfDocument(str(out_path))
        for index, pdf_page in enumerate(pdf, start=1):
            png = OUT / f"page-{index:02d}.png"
            pdf_page.render(scale=1.55).to_pil().save(png)
        print(f"proofs {OUT / 'page-01.png'} … {OUT / f'page-{len(pdf):02d}.png'}")

    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
