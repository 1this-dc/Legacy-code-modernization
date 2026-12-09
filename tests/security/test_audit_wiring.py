"""The audit trail is actually written by the API and pruned from the CLI."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from xray import pipeline
from xray.api.app import create_app
from xray.cli import main

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "fixtures/carddemo"
TOKEN = "audit-test-token"


def events(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


@pytest.fixture(scope="module")
def snapshot(tmp_path_factory) -> Path:
    target = tmp_path_factory.mktemp("audit-api") / "snap"
    pipeline.analyze(FIXTURES, target)
    return target


@pytest.fixture(scope="module")
def secured(snapshot: Path, tmp_path_factory):
    log = tmp_path_factory.mktemp("audit-trail") / "audit.jsonl"
    return TestClient(create_app(snapshot, token=TOKEN, audit_log=log)), log


def test_api_records_denied_and_allowed_requests(secured):
    client, log = secured
    assert client.get("/api/overview").status_code == 401
    assert (
        client.get(
            "/api/overview", headers={"Authorization": f"Bearer {TOKEN}"}
        ).status_code
        == 200
    )

    records = events(log)
    assert [record["status"] for record in records] == [401, 200]
    assert [record["outcome"] for record in records] == ["denied", "ok"]
    assert all(record["route"] == "/api/overview" for record in records)
    assert all(record["event"] == "api.request" for record in records)
    assert all(TOKEN not in json.dumps(record) for record in records)


def test_api_does_not_audit_the_public_health_probe(secured):
    client, log = secured
    before = len(events(log))
    assert client.get("/api/health").status_code == 200
    assert len(events(log)) == before


def test_api_fails_the_request_when_the_trail_cannot_be_written(
    snapshot: Path, tmp_path: Path
):
    """An unauditable read is refused, not served silently."""

    blocked = tmp_path / "audit.jsonl"
    blocked.mkdir()
    client = TestClient(
        create_app(snapshot, token=TOKEN, audit_log=blocked),
        raise_server_exceptions=False,
    )

    response = client.get(
        "/api/overview", headers={"Authorization": f"Bearer {TOKEN}"}
    )

    assert response.status_code == 500
    # Liveness is excluded from the trail, so it still answers.
    assert client.get("/api/health").status_code == 200


def test_cli_prune_reports_and_rewrites(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.delenv("XRAY_AUDIT_LOG", raising=False)
    log = tmp_path / "audit.jsonl"
    stale = (datetime.now(timezone.utc) - timedelta(days=90)).strftime(
        "%Y-%m-%dT%H:%M:%S.%fZ"
    )
    log.write_text(
        json.dumps({"v": 1, "ts": stale, "event": "api.request"}) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    assert main(["audit", "prune", "--log", str(log), "--keep-days", "30"]) == 0

    out = capsys.readouterr().out
    assert "removed=1" in out
    assert "kept=0" in out
    assert log.read_text(encoding="utf-8") == ""


def test_cli_prune_requires_a_log(monkeypatch):
    monkeypatch.delenv("XRAY_AUDIT_LOG", raising=False)
    with pytest.raises(SystemExit) as caught:
        main(["audit", "prune", "--keep-days", "30"])
    assert caught.value.code == 2
