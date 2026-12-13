"""The tag gate for the recorded local audit (scripts/check_audit_record.py)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "scripts/check_audit_record.py"
AUDITED = "src/xray/pipeline.py"


def load_gate():
    spec = importlib.util.spec_from_file_location("check_audit_record", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def build_record(source_hash: str) -> dict:
    return {
        "model": "qwen3.5:9b",
        "date": "2026-12-12",
        "method": "scripts/local_security_audit.py",
        "status": "triaged",
        "findings": {
            "total": 54,
            "confirmed": 0,
            "confirmed_high_critical": 0,
            "critical": 8,
            "high": 40,
            "medium": 6,
        },
        "sources": {AUDITED: source_hash},
    }


@pytest.fixture
def gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A gate rooted in tmp_path, with one clean audited file."""
    module = load_gate()
    record = tmp_path / "docs/security/local-audit.json"
    record.parent.mkdir(parents=True)
    source = tmp_path / AUDITED
    source.parent.mkdir(parents=True)
    source.write_bytes(b"VERSION = '0.2.2'\n")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "RECORD", record)

    def write(record_body: dict | None = None) -> Path:
        body = record_body if record_body is not None else build_record(digest(source.read_bytes()))
        record.write_text(json.dumps(body, indent=2), encoding="utf-8")
        return record

    return module, write


def test_matching_record_passes(gate, capsys: pytest.CaptureFixture[str]):
    _, write = gate
    write()

    assert gate[0].main() == 0
    out = capsys.readouterr().out
    assert "model=qwen3.5:9b" in out
    assert "status=triaged files=1 findings=54 confirmed=0" in out


def test_missing_record_fails(gate, capsys: pytest.CaptureFixture[str]):
    module, _ = gate

    assert module.main() == 1
    assert "audit record is missing" in capsys.readouterr().out


def test_untriaged_record_fails(gate, capsys: pytest.CaptureFixture[str]):
    module, write = gate
    record = build_record(digest((module.ROOT / AUDITED).read_bytes()))
    record["status"] = "raw"
    write(record)

    assert module.main() == 1
    assert "not 'triaged'" in capsys.readouterr().out


def test_stale_file_hash_fails(gate, capsys: pytest.CaptureFixture[str]):
    module, write = gate
    stale = build_record(digest(b"VERSION = '0.2.1'\n"))
    write(stale)
    (module.ROOT / AUDITED).write_bytes(b"VERSION = '0.2.2'\n")

    assert module.main() == 1
    out = capsys.readouterr().out
    assert "audited files changed since the recorded audit" in out
    assert AUDITED in out


def test_confirmed_high_finding_fails(gate, capsys: pytest.CaptureFixture[str]):
    module, write = gate
    record = build_record(digest((module.ROOT / AUDITED).read_bytes()))
    record["findings"]["confirmed_high_critical"] = 1
    write(record)

    assert module.main() == 1
    assert "confirms 1 High/Critical finding(s)" in capsys.readouterr().out
