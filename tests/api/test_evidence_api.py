"""Evidence, dead-code and rules endpoints, including traversal probes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from xray.api.app import create_app
from xray import pipeline
from xray.harness.evidence import build_evidence, write_evidence
from xray.snapshot_schema import load_snapshot_document

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    base = tmp_path_factory.mktemp("evidence-api")
    snapshot = base / "snap"
    java = base / "java"
    pipeline.analyze(FX, snapshot)
    pipeline.generate(snapshot, java)
    return snapshot, TestClient(create_app(snapshot, java_dir=java))


def test_evidence_endpoint_serves_the_pack(site):
    snapshot, client = site
    response = client.get("/api/evidence")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == json.loads((snapshot / "evidence.json").read_text(encoding="utf-8"))


def test_evidence_download_sets_an_attachment_filename(site):
    _, client = site
    response = client.get("/api/evidence?download=1")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="evidence.json"'


def test_evidence_sha256_endpoint_matches_the_file(site):
    snapshot, client = site
    response = client.get("/api/evidence.sha256")
    assert response.status_code == 200
    digest = (snapshot / "evidence.json.sha256").read_text().strip()
    assert response.text.strip() == digest
    assert hashlib.sha256((snapshot / "evidence.json").read_bytes()).hexdigest() == digest


def test_dead_endpoint_matches_the_graph(site):
    _, client = site
    response = client.get("/api/dead")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    dead = response.json()
    assert any(item["paragraph"] == "9000-LEGACY-ADJUSTMENT" for item in dead)
    assert all({"program", "paragraph", "file", "line", "reason"} <= set(item) for item in dead)


def test_rules_endpoint_is_flat_and_cited(site):
    _, client = site
    response = client.get("/api/rules")
    assert response.status_code == 200
    rules = response.json()
    assert len(rules) == 4
    assert all(rule["program"] and rule["citation"].count(":") == 1 for rule in rules)
    assert {rule["target"] for rule in rules} == {
        "ACCT-CURR-BAL",
        "WS-BALANCE",
        "WS-DAILY-INT-CALC",
        "WS-TOTAL-INT",
    }


def test_evidence_never_exposes_the_workspace_root(site):
    _, client = site
    text = client.get("/api/evidence").text
    assert str(FX.as_posix()) not in text
    assert "C:/Users/" not in text


def test_api_responses_are_not_cacheable(site):
    _, client = site
    for path in ("/api/overview", "/api/graph", "/api/dead", "/api/rules", "/api/evidence"):
        assert client.get(path).headers["cache-control"] == "no-store", path


def test_new_endpoints_reject_traversal(site):
    _, client = site
    for path in (
        "/api/dead/../../app.py",
        "/api/rules/%2e%2e%2f%2e%2e%2fapp.py",
        "/api/evidence/../../etc/passwd",
        "/api/evidence.sha256/../../../etc/passwd",
    ):
        assert client.get(path).status_code == 404, path


def test_evidence_download_parameter_cannot_name_a_file(site):
    _, client = site
    response = client.get("/api/evidence", params={"download": "../../etc/passwd"})
    assert response.status_code == 422
    assert "PRIVATE" not in response.text


def test_dashboard_exposes_the_export_button(site):
    _, client = site
    html = client.get("/").text
    assert 'id="export-evidence"' in html
    assert "/api/evidence?download=1" in html


def test_equivalence_and_overview_use_signed_evidence_telemetry(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    document = load_snapshot_document(snapshot)
    telemetry = {
        "mode": "junit",
        "ok": True,
        "tests": 10,
        "passed": 10,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "duration_seconds": 0.271,
        "suites": ["CBACT04CEquivalenceTest", "CBTRN02CEquivalenceTest"],
        "programs_expected": ["CBACT04C", "CBTRN02C"],
        "programs_executed": ["CBACT04C", "CBTRN02C"],
        "vector_counts": {
            "CBACT04C": {"expected": 8, "executed": 8, "passed": 8},
            "CBTRN02C": {"expected": 2, "executed": 2, "passed": 2},
        },
    }
    write_evidence(snapshot, build_evidence(None, document, junit=telemetry))
    # A writable sidecar must not be able to contradict the signed evidence.
    (snapshot / "junit.json").write_text(
        json.dumps({"mode": "junit", "ok": True, "tests": 999, "passed": 999}),
        encoding="utf-8",
    )
    client = TestClient(create_app(snapshot))

    equivalence = client.get("/api/equivalence").json()
    junit = equivalence["junit"]
    assert junit["mode"] == "junit"
    assert junit["passed"] == junit["tests"] == 10
    assert junit["tests"] != 999
    assert junit["failed"] == 0
    assert junit["skipped"] == 0
    assert junit["duration_seconds"] == 0.271
    assert junit["vector_counts"]["CBACT04C"]["executed"] == 8

    overview = client.get("/api/overview").json()
    assert overview["parity"]["junit"]["tests"] == 10
    assert overview["parity"]["junit"]["duration_seconds"] == 0.271
