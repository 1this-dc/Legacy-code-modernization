"""generate and harness emit must replay from the snapshot alone.

An appliance archives the snapshot and may delete the COBOL tree. These tests
analyze a copy of the fixture, delete the copy, and require both downstream
steps to produce byte-identical output from the archive.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from xray import pipeline
from xray.snapshot_schema import SnapshotValidationError

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_snapshot_embeds_the_ir_and_the_parity_vectors(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    data = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))

    names = {program["name"] for program in data["programs"]}
    assert set(data["ir"]) == names
    for program in data["ir"].values():
        assert program["paragraphs"]
        assert program["entry"]
        assert program["globals"]
    for program in data["programs"]:
        assert program["source"]
        assert "IDENTIFICATION DIVISION" in program["source"]
    assert data["equivalence"]["cases"]
    for case in data["equivalence"]["cases"]:
        assert case["program"] and case["case_id"]


def test_generate_and_harness_emit_survive_deleting_the_sources(tmp_path):
    sources = tmp_path / "sources"
    shutil.copytree(FX, sources)
    snapshot = tmp_path / "snap"
    pipeline.analyze(sources, snapshot)

    live = tmp_path / "live"
    pipeline.harness_emit(snapshot, live)
    pipeline.generate(snapshot, live)

    # The archive is now the only input: the COBOL tree is gone.
    shutil.rmtree(sources)
    assert not sources.exists()

    archived = tmp_path / "archived"
    pipeline.harness_emit(snapshot, archived)
    pipeline.generate(snapshot, archived)

    assert _files(live) == _files(archived)
    assert list(archived.rglob("*Service.java"))
    assert len(list(archived.rglob("*EquivalenceTest.java"))) == 2


def test_generate_accepts_the_snapshot_json_file(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)

    java = tmp_path / "java"
    pipeline.generate(snapshot / "snapshot.json", java)

    assert list(java.rglob("*Service.java"))
    assert (snapshot / "evidence.json").exists()
    assert json.loads((snapshot / "evidence.json").read_text(encoding="utf-8"))["java"]["files"]


def test_generate_reports_a_snapshot_without_embedded_ir(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    path = snapshot / "snapshot.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("ir")
    path.write_text(json.dumps(data), encoding="utf-8")

    try:
        pipeline.generate(snapshot, tmp_path / "java")
    except SnapshotValidationError as error:
        assert "ir" in str(error).lower()
    else:  # pragma: no cover - the strict loader must fire
        raise AssertionError("generate accepted a snapshot without IR")
