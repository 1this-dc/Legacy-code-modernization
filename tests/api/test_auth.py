"""Optional local bearer auth for the dashboard API."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from xray import pipeline
from xray.api.app import create_app

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"
TOKEN = "local-test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture(scope="module")
def secured(tmp_path_factory):
    snapshot = tmp_path_factory.mktemp("auth-snap")
    pipeline.analyze(FX, snapshot)
    return TestClient(create_app(snapshot, token=TOKEN))


def test_health_is_public_even_with_a_token(secured):
    for path in ("/api/health", "/healthz"):
        response = secured.get(path)
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_api_requires_a_bearer_token(secured):
    response = secured.get("/api/overview")
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Bearer")
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"detail": "authentication required"}


def test_wrong_or_malformed_tokens_are_rejected(secured):
    for headers in (
        {"Authorization": "Bearer wrong-token"},
        {"Authorization": TOKEN},
        {"Authorization": "Basic " + TOKEN},
    ):
        assert secured.get("/api/overview", headers=headers).status_code == 401


def test_correct_token_reaches_sensitive_endpoints(secured):
    assert secured.get("/api/overview", headers=AUTH).status_code == 200
    assert secured.get("/api/programs/CBACT04C", headers=AUTH).status_code == 200
    assert secured.get("/api/evidence", headers=AUTH).status_code == 200
    download = secured.get("/api/evidence?download=1", headers=AUTH)
    assert download.status_code == 200
    assert download.headers["content-disposition"] == 'attachment; filename="evidence.json"'


def test_evidence_is_protected_without_the_token(secured):
    assert secured.get("/api/evidence").status_code == 401
    assert secured.get("/api/evidence.sha256").status_code == 401
    assert secured.get("/api/dead").status_code == 401
    assert secured.get("/api/rules").status_code == 401


def test_dashboard_shell_and_static_assets_remain_public(secured):
    # The shell contains no source or vectors; the APIs behind it are guarded.
    assert secured.get("/").status_code == 200
    assert secured.get("/static/app.css").status_code == 200
    assert secured.get("/static/app.js").status_code == 200
