"""The public site keeps the landing page and the package index side by side."""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_sales_site  # noqa: E402


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.assets: list[str] = []
        self.scripts: list[str] = []
        self.stylesheets: list[str] = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])
        if tag == "script":
            self.scripts.append(values.get("src") or "inline")
        if tag == "link" and values.get("rel") == "stylesheet":
            self.stylesheets.append(values.get("href") or "")
        if tag in {"img", "source", "iframe", "video", "audio", "object", "embed"}:
            if values.get("src"):
                self.assets.append(values["src"])
            if values.get("data"):
                self.assets.append(values["data"])
        if values.get("srcset"):
            self.assets.extend(
                candidate.strip().split(" ")[0]
                for candidate in values["srcset"].split(",")
                if candidate.strip()
            )


def _parse(path: Path) -> _Page:
    page = _Page()
    page.feed(path.read_text(encoding="utf-8"))
    page.close()
    return page


def _dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "cobol_xray-1.0.0-py3-none-any.whl").write_bytes(b"wheel")
    (dist / "cobol_xray-1.0.0.tar.gz").write_bytes(b"sdist")
    return dist


def test_build_keeps_the_index_and_the_landing_page(tmp_path):
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<h1>landing</h1>", encoding="utf-8")
    (site / "assets" / "style.css").write_text("body{}", encoding="utf-8")
    (site / "README.md").write_text("operator notes", encoding="utf-8")

    out = tmp_path / "_site"
    build_sales_site.build(_dist(tmp_path), site, out)

    assert (out / "index.html").read_text(encoding="utf-8") == "<h1>landing</h1>"
    assert (out / "assets" / "style.css").is_file()
    assert not (out / "README.md").exists()
    index = (out / "simple" / "cobol-xray" / "index.html").read_text(encoding="utf-8")
    assert "cobol_xray-1.0.0-py3-none-any.whl#sha256=" in index
    assert "cobol_xray-1.0.0.tar.gz#sha256=" in index


def test_build_refuses_a_site_that_shadows_the_index(tmp_path):
    site = tmp_path / "site"
    (site / "simple").mkdir(parents=True)
    (site / "index.html").write_text("<h1>landing</h1>", encoding="utf-8")

    with pytest.raises(SystemExit, match="shadow"):
        build_sales_site.build(_dist(tmp_path), site, tmp_path / "_site")


def test_the_shipped_landing_page_is_self_contained():
    page = _parse(ROOT / "site" / "index.html")

    assert page.scripts == []
    assert page.stylesheets == []
    assert page.ids >= {"main", "top", "how", "evidence", "pricing", "limits", "faq"}
    for link in page.links:
        assert not link.startswith("javascript:"), link
        if link.startswith("#"):
            assert link[1:] in page.ids, f"missing anchor target: {link}"
        else:
            assert link.startswith(("https://", "mailto:")), link

    for asset in page.assets:
        if asset.startswith(("http://", "https://", "data:")):
            continue
        assert (ROOT / "site" / asset).is_file(), f"missing local asset: {asset}"

    text = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    for raw in re.findall(r"url\(([^)]+)\)", text):
        target = raw.strip().strip("'\"")
        if target.startswith(("http://", "https://", "data:", "#")):
            continue
        assert (ROOT / "site" / target).is_file(), f"missing CSS asset: {target}"


def test_the_shipped_landing_page_states_the_release_and_limits():
    text = (ROOT / "site" / "index.html").read_text(encoding="utf-8")

    assert "1.0.0" in text
    assert "Apache-2.0" in text
    assert "not a third-party audit" in text
    assert "CICS" in text and "DB2" in text
    assert "$150,000" in text and "$1.5M" in text
    # The model boundary is the one claim a technical buyer will test.
    assert "used only for the security review" not in text
    assert "MCP refactor tool" in text
    # No invented customer proof on the public page.
    assert not re.search(r"(?i)testimonial|case stud(y|ies) from", text)


def test_the_pages_workflow_publishes_the_page_and_the_index():
    workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(
        encoding="utf-8"
    )

    assert "branches: [main]" in workflow
    assert "build_sales_site.py --dist dist --site site --out _site" in workflow
    assert "path: _site" in workflow
    assert "deploy-pages" in workflow


def test_the_paid_prices_agree_across_the_pack():
    documents = {
        "COMMERCIAL.md": ROOT / "docs" / "COMMERCIAL.md",
        "PILOT_OFFER.md": ROOT / "docs" / "PILOT_OFFER.md",
        "ORDER_FORM.md": ROOT / "docs" / "legal" / "ORDER_FORM.md",
        "ENTERPRISE_LICENCE.md": ROOT / "docs" / "legal" / "ENTERPRISE_LICENCE.md",
    }

    for name, path in documents.items():
        text = path.read_text(encoding="utf-8")
        assert "150,000" in text, f"{name} does not state the assessment fee"
        assert "1,500,000" in text, f"{name} does not state the annual fee"
        assert "1,350,000" in text, f"{name} does not state the year-one fee"
        assert "signed within 90 days" in text, f"{name} does not state the credit trigger"

    page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    for figure in ("$150,000", "$1.5M", "$1.35M"):
        assert figure in page, f"the landing page is missing {figure}"
