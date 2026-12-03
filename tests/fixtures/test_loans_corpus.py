"""The second corpus must generalize beyond the three CardDemo programs.

It exercises EVALUATE, PERFORM THRU, CALL, COMP-3 and level-88 flags, and its
expected values are a deterministic reference fixture derived longhand rather
than from the interpreter. GnuCOBOL is optional on this host; when it is absent
the reference fixture is the Tier-B oracle.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from xray import pipeline

FX = Path(__file__).resolve().parents[2] / "fixtures/loans"
EXPECTED_PROGRAMS = {"LNMAIN", "LNINT"}


def test_manifest_hashes_match_and_lists_reference_vectors():
    manifest = json.loads((FX / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["files"]
    for entry in manifest["files"]:
        digest = hashlib.sha256((FX / entry["path"]).read_bytes()).hexdigest()
        assert digest == entry["sha256"], entry["path"]
    paths = {entry["path"] for entry in manifest["files"]}
    assert "expected/parity_vectors.csv" in paths
    assert "expected/tier_b_reference.json" in paths


def test_corpus_exercises_evaluate_perform_thru_call_comp3_and_88_levels():
    source = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted((FX / "cobol").glob("*.cbl"))
    ).upper()
    for construct in ("EVALUATE", "PERFORM", "THRU", "CALL", "COMP-3", "88 "):
        assert construct in source, construct
    assert len(list((FX / "cobol").glob("*.cbl"))) == 2


def test_analyze_runs_the_call_subprogram_and_matches_every_reference_vector(tmp_path):
    snapshot = tmp_path / "snap"
    pipeline.analyze(FX, snapshot)
    data = json.loads((snapshot / "snapshot.json").read_text(encoding="utf-8"))

    assert data["coverage"]["clean"], data["coverage"]["unsupported"]
    assert {program["name"] for program in data["programs"]} == EXPECTED_PROGRAMS
    assert data["equivalence"]["total"] == 11, data["equivalence"]
    assert data["equivalence"]["passed"] == 11, [
        row for row in data["equivalence"]["rows"] if row["status"] != "pass"
    ]
    assert data["equivalence"]["cases_run"] == 5
    assert {case["program"] for case in data["equivalence"]["cases"]} == EXPECTED_PROGRAMS


def test_reference_oracle_is_deterministic_and_matches_the_declared_tier(tmp_path):
    reference = json.loads(
        (FX / "expected/tier_b_reference.json").read_text(encoding="utf-8")
    )
    assert reference["oracle"] == "reference"
    assert reference["tier"] == "B"
    assert len(reference["cases"]) == 5

    first = tmp_path / "first"
    second = tmp_path / "second"
    pipeline.analyze(FX, first)
    pipeline.analyze(FX, second)
    assert (first / "snapshot.json").read_bytes() == (second / "snapshot.json").read_bytes()

    snapshot = json.loads((first / "snapshot.json").read_text(encoding="utf-8"))
    rows = {
        (row["program"], row["case_id"], row["field"]): row
        for row in snapshot["equivalence"]["rows"]
    }
    for case in reference["cases"]:
        assert case["expected"], case
        assert case["arithmetic"], case
        for field, value in case["expected"].items():
            row = rows[(case["program"], case["case_id"], field)]
            assert row["expected"] == value, row
            assert row["status"] == "pass", row
