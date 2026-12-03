import json
import re
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from xray.api.app import create_app
from xray import pipeline

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"
API_DIR = Path(__file__).resolve().parents[2] / "src/xray/api"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    snapshot = tmp_path_factory.mktemp("snap")
    java = tmp_path_factory.mktemp("java")
    pipeline.analyze(FX, snapshot)
    pipeline.generate(snapshot, java)
    return TestClient(create_app(snapshot, java_dir=java))


def test_graph_contains_every_node_kind(built):
    graph = built.get("/api/graph").json()
    kinds = {node["kind"] for node in graph["nodes"]}
    assert {"program", "copybook", "jcl", "table"} <= kinds
    assert graph["edges"]


def test_unreachable_program_is_flagged_dead(built):
    graph = built.get("/api/graph").json()
    dead = [n["id"] for n in graph["nodes"] if n["dead"]]
    assert "CBACT01C" in dead
    assert any(d["paragraph"] == "9000-LEGACY-ADJUSTMENT" for d in graph["dead"])


def test_equivalence_reports_full_agreement(built):
    data = built.get("/api/equivalence").json()
    assert data["total"] == 10
    assert data["passed"] == 10
    assert data["cases_run"] == 6
    assert data["percent"] == 100.0
    assert data["fields_compared"] == 3
    assert {row["program"] for row in data["rows"]} == {"CBACT04C", "CBTRN02C"}
    assert all(row["status"] == "pass" and Decimal(row["delta"]) == 0 for row in data["rows"])


def test_program_detail_exposes_cobol_rules_and_java(built):
    detail = built.get("/api/programs/CBACT04C").json()
    assert "COMPUTE" in detail["cobol"]
    assert len(detail["rules"]) == 2
    assert "@Service" in detail["java"]
    assert "RoundingMode.DOWN" in detail["java"]


def test_overview_matches_snapshot(built):
    overview = built.get("/api/overview").json()
    assert overview["programs"] == 3
    assert overview["parity"]["percent"] == 100.0
    assert overview["coverage"]["clean"] is True


def test_unknown_program_is_404(built):
    assert built.get("/api/programs/NOPE").status_code == 404


def test_health_endpoints_answer_without_auth(built):
    for path in ("/api/health", "/healthz"):
        response = built.get(path)
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_shipped_assets_reference_no_external_origin():
    """No fetched remote resource: comments and licence banners are fine."""
    files = list((API_DIR / "templates").rglob("*.html"))
    files += list((API_DIR / "static").glob("*.js")) + list((API_DIR / "static").glob("*.css"))
    pattern = re.compile(r"https?://(?!127\.0\.0\.1|localhost)")
    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
        assert not pattern.search(text), path.name


def test_index_renders_all_three_views(built):
    html = built.get("/").text
    for marker in ("view-graph", "view-diff", "view-parity"):
        assert marker in html
    assert "/static/vendor/cytoscape.min.js" in html
