"""The snapshot digest must identify the source tree, not its location."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from xray import pipeline
from xray.snapshot import canonical_manifest, manifest_digest

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def _copy(dst: Path) -> Path:
    shutil.copytree(FX, dst)
    return dst


def test_canonical_manifest_uses_relative_posix_paths():
    manifest = canonical_manifest(FX)
    assert manifest["files"]
    for entry in manifest["files"]:
        assert not entry["path"].startswith("/")
        assert "\\" not in entry["path"]
        assert ":" not in entry["path"]
        assert len(entry["sha256"]) == 64


def test_manifest_digest_is_path_independent(tmp_path):
    manifest = canonical_manifest(FX)
    moved = _copy(tmp_path / "elsewhere" / "renamed")
    assert manifest_digest(canonical_manifest(moved)) == manifest_digest(manifest)


def test_analyze_hash_is_path_independent(tmp_path):
    first = pipeline.analyze(_copy(tmp_path / "one" / "carddemo"), tmp_path / "out-one")
    second = pipeline.analyze(_copy(tmp_path / "two" / "renamed"), tmp_path / "out-two")
    assert first["sha256"] == second["sha256"]


def test_analyze_hash_ignores_line_endings(tmp_path):
    plain = _copy(tmp_path / "plain")
    crlf = _copy(tmp_path / "crlf")
    for path in crlf.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".cbl", ".cpy", ".jcl", ".csv"}:
            text = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            path.write_bytes(text)

    first = pipeline.analyze(plain, tmp_path / "out-plain")
    second = pipeline.analyze(crlf, tmp_path / "out-crlf")
    assert first["sha256"] == second["sha256"]


def test_snapshot_stores_the_manifest_and_digest(tmp_path):
    out = tmp_path / "snap"
    result = pipeline.analyze(FX, out)
    snapshot = json.loads((out / "snapshot.json").read_text(encoding="utf-8"))

    assert snapshot["sha256"] == result["sha256"]
    assert snapshot["manifest"]["schema"] == 1
    assert manifest_digest(snapshot["manifest"]) == result["sha256"]
    # The snapshot carries source and IR, never the host root.
    assert "root" not in snapshot
    assert str(FX.as_posix()) not in json.dumps(snapshot["manifest"], sort_keys=True)
