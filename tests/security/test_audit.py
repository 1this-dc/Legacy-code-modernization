"""Structured audit events and retention (SEC-09)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from xray.audit import AuditLog, prune, token_fingerprint

NOW = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)


def fmt(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def read_events(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_events(path: Path, stamps: list[str]) -> None:
    payload = "".join(
        json.dumps({"v": 1, "ts": stamp, "event": "api.request"}) + "\n"
        for stamp in stamps
    )
    path.write_text(payload, encoding="utf-8", newline="\n")


def test_emit_writes_one_json_object_per_line(tmp_path: Path):
    log = AuditLog(tmp_path / "audit.jsonl")
    first = log.emit("api.request", route="/api/overview", status=200)
    second = log.emit("mcp.tool", tool="analyze_cobol_module", outcome="ok")

    events = read_events(log.path)
    assert [event["event"] for event in events] == ["api.request", "mcp.tool"]
    assert events[0]["route"] == "/api/overview"
    assert events[0]["status"] == 200
    assert events[1]["tool"] == "analyze_cobol_module"
    assert all(event["v"] == 1 for event in events)
    assert first["ts"].endswith("Z")
    assert second["ts"].endswith("Z")


def test_emit_drops_none_fields_and_sorts_keys(tmp_path: Path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.emit("api.request", route="/api/rules", token_id=None, status=200)

    raw = (tmp_path / "audit.jsonl").read_text(encoding="utf-8").strip()
    assert "token_id" not in raw
    assert raw == json.dumps(json.loads(raw), ensure_ascii=False, sort_keys=True)


def test_emit_refuses_to_record_a_credential(tmp_path: Path):
    log = AuditLog(tmp_path / "audit.jsonl")
    for field in ("token", "authorization", "password", "secret"):
        with pytest.raises(ValueError, match="credential"):
            log.emit("api.request", **{field: "must-not-land"})
    assert not (tmp_path / "audit.jsonl").exists()


def test_emit_fails_loudly_when_the_trail_cannot_be_written(tmp_path: Path):
    blocked = tmp_path / "audit.jsonl"
    blocked.mkdir()  # a directory cannot be opened for append

    with pytest.raises(OSError):
        AuditLog(blocked).emit("api.request", route="/api/overview", status=200)

    assert list(blocked.iterdir()) == []


def test_emit_requires_an_event_name(tmp_path: Path):
    with pytest.raises(ValueError):
        AuditLog(tmp_path / "audit.jsonl").emit("")


def test_disabled_log_shapes_records_without_writing(tmp_path: Path):
    log = AuditLog(None)
    record = log.emit("mcp.tool", tool="analyze_cobol_module")

    assert log.enabled is False
    assert record["event"] == "mcp.tool"
    assert record["tool"] == "analyze_cobol_module"
    assert list(tmp_path.iterdir()) == []


def test_fingerprint_is_stable_short_and_not_the_token():
    first = token_fingerprint("local-test-token")

    assert first == token_fingerprint("local-test-token")
    assert first != token_fingerprint("other-token")
    assert first is not None
    assert first.startswith("sha256:")
    assert len(first) == len("sha256:") + 12
    assert "local-test-token" not in first
    assert token_fingerprint(None) is None


def test_prune_drops_events_older_than_the_window(tmp_path: Path):
    log = tmp_path / "audit.jsonl"
    write_events(
        log,
        [
            fmt(NOW - timedelta(days=40)),
            fmt(NOW - timedelta(days=31)),
            fmt(NOW - timedelta(days=30)),  # exactly on the cutoff: kept
            fmt(NOW - timedelta(days=1)),
        ],
    )

    result = prune(log, keep_days=30, now=NOW)

    assert result["removed"] == 2
    assert result["kept"] == 2
    assert result["unparsed"] == 0
    assert result["cutoff"] == fmt(NOW - timedelta(days=30))
    assert len(read_events(log)) == 2


def test_prune_keeps_unparsable_lines_and_counts_them(tmp_path: Path):
    log = tmp_path / "audit.jsonl"
    write_events(log, [fmt(NOW)])
    with log.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("not json\n")
        handle.write(json.dumps({"v": 1, "event": "missing-ts"}) + "\n")

    result = prune(log, keep_days=7, now=NOW)

    assert result["unparsed"] == 2
    assert result["kept"] == 1
    assert result["removed"] == 0
    text = log.read_text(encoding="utf-8")
    assert "not json" in text
    assert "missing-ts" in text


def test_dry_run_reports_without_rewriting(tmp_path: Path):
    log = tmp_path / "audit.jsonl"
    write_events(log, [fmt(NOW - timedelta(days=90))])
    before = log.read_bytes()

    result = prune(log, keep_days=30, now=NOW, dry_run=True)

    assert result["removed"] == 1
    assert result["dry_run"] is True
    assert log.read_bytes() == before


def test_prune_on_missing_file_is_a_no_op(tmp_path: Path):
    missing = tmp_path / "absent.jsonl"

    result = prune(missing, keep_days=30, now=NOW)

    assert result == {
        "path": str(missing),
        "kept": 0,
        "removed": 0,
        "unparsed": 0,
        "cutoff": fmt(NOW - timedelta(days=30)),
        "dry_run": False,
    }
    assert not missing.exists()


def test_prune_rejects_a_negative_window(tmp_path: Path):
    with pytest.raises(ValueError):
        prune(tmp_path / "audit.jsonl", keep_days=-1)
