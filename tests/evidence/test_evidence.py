"""The evidence pack: canonical hash, coverage, rules, vectors, Java hashes."""

from __future__ import annotations

import hashlib
import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from xray import pipeline

ROOT = Path(__file__).resolve().parents[2]
FX = ROOT / "fixtures/carddemo"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("evidence")
    snapshot = base / "snap"
    java = base / "java"
    pipeline.analyze(FX, snapshot)
    pipeline.harness_emit(snapshot, java)
    pipeline.generate(snapshot, java)
    return base, snapshot, java


def _evidence(snapshot: Path) -> dict:
    return json.loads((snapshot / "evidence.json").read_text(encoding="utf-8"))


def test_evidence_json_and_sha256_are_written(built):
    _, snapshot, _ = built
    payload = snapshot / "evidence.json"
    digest = snapshot / "evidence.json.sha256"
    assert payload.exists() and digest.exists()
    assert hashlib.sha256(payload.read_bytes()).hexdigest() == digest.read_text().strip()


def test_pack_binds_the_canonical_snapshot(built):
    _, snapshot, _ = built
    data = _evidence(snapshot)
    assert data["snapshot"]["sha256"] == (snapshot / "SHA256").read_text().strip()
    assert data["snapshot"]["manifest"]["files"]
    assert data["schema"] == 1
    assert data["tool"]["version"]


def test_pack_carries_per_program_coverage(built):
    _, snapshot, _ = built
    data = _evidence(snapshot)
    assert len(data["programs"]) == 3
    for program in data["programs"]:
        assert program["coverage"]["clean"] is True
        assert program["coverage"]["unsupported"] == []
        assert program["file"].endswith(".cbl")


def test_pack_carries_rules_with_exact_citations(built):
    _, snapshot, _ = built
    rules = _evidence(snapshot)["rules"]
    assert len(rules) == 4
    for rule in rules:
        file_name, line = rule["citation"].rsplit(":", 1)
        assert file_name.endswith(".cbl")
        assert int(line) > 0
        assert rule["statement"]
        assert rule["statement"].startswith(rule["target"] + " =")


def test_pack_lists_compared_vectors_not_field_counts(built):
    _, snapshot, _ = built
    matrix = _evidence(snapshot)["equivalence"]
    assert matrix["total"] == 10
    assert matrix["passed"] == 10
    assert matrix["cases_run"] == 6
    assert matrix["fields_compared"] == 3
    assert matrix["fields"] == [
        "WS-BALANCE",
        "WS-DAILY-INT-CALC",
        "WS-TOTAL-INT",
    ]
    assert len(matrix["cases"]) == 10
    for case in matrix["cases"]:
        assert case["status"] == "pass"
        assert case["expected"] == case["actual"]
        assert Decimal(case["delta"]) == 0
        assert case["program"] in {"CBACT04C", "CBTRN02C"}


def test_pack_hashes_every_emitted_java_file_and_records_compile_status(built):
    _, snapshot, java = built
    files = _evidence(snapshot)["java"]["files"]
    assert len(files) == 3
    for entry in files:
        path = java / entry["path"]
        assert path.exists()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
    compile_report = _evidence(snapshot)["java"]["compile"]
    assert compile_report["ok"] is True
    assert compile_report["mode"] in {"javac", "javalang"}


def test_pack_is_byte_stable_across_runs_and_paths(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    copy = tmp_path / "renamed"
    shutil.copytree(FX, copy)

    pipeline.analyze(FX, first)
    pipeline.analyze(copy, second)
    # Analyze-only packs cannot include Java; compare their core document.
    left = json.loads((first / "evidence.json").read_text(encoding="utf-8"))
    right = json.loads((second / "evidence.json").read_text(encoding="utf-8"))
    assert left["snapshot"] == right["snapshot"]
    assert left["programs"] == right["programs"]
    assert left["rules"] == right["rules"]
    assert left["equivalence"] == right["equivalence"]


def test_pack_contains_no_absolute_workspace_path(built):
    _, snapshot, _ = built
    text = (snapshot / "evidence.json").read_text(encoding="utf-8")
    assert str(FX.as_posix()) not in text
    assert "C:/Users/" not in text
    assert "\\\\Users\\\\" not in text
